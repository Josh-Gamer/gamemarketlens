import { lazy, type ComponentType } from "react";

import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { LazyWorkspaceBoundary } from "./LazyWorkspaceBoundary";

describe("LazyWorkspaceBoundary", () => {
  it("announces pending work and applies the exact focus request after the leaf mounts", async () => {
    let resolveModule!: (module: { default: ComponentType }) => void;
    const modulePromise = new Promise<{ default: ComponentType }>((resolve) => {
      resolveModule = resolve;
    });
    const DeferredLeaf = lazy(() => modulePromise);
    const focusSpy = vi.spyOn(HTMLElement.prototype, "focus");

    render(<LazyWorkspaceBoundary
      active
      boundaryId="deferred-leaf"
      focusRequest={{ fallbackId: "deferred-leaf-heading", revision: 1 }}
      label="Deferred leaf"
      onReturn={vi.fn()}
      returnLabel="Back to owner"
    >
      <DeferredLeaf />
    </LazyWorkspaceBoundary>);

    const pending = screen.getByRole("status");
    expect(pending).toHaveAttribute("aria-busy", "true");
    expect(pending).toHaveAttribute("aria-live", "polite");
    expect(pending).toHaveTextContent("Loading Deferred leaf…");

    await act(async () => {
      resolveModule({
        default: () => <h2 id="deferred-leaf-heading" tabIndex={-1}>Deferred leaf</h2>
      });
      await modulePromise;
    });

    expect(await screen.findByRole("heading", { name: "Deferred leaf" })).toHaveFocus();
    expect(focusSpy).toHaveBeenCalledTimes(1);
    focusSpy.mockRestore();
  });

  it("isolates a rejected chunk without exposing details or crashing the app", async () => {
    const returnToOwner = vi.fn();
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const RejectedLeaf = lazy(async () => {
      throw new Error("https://private.invalid/assets/secret-chunk-name.js stack-detail");
    });

    render(<>
      <h1>Primary research remains mounted</h1>
      <LazyWorkspaceBoundary
        active
        boundaryId="rejected-leaf"
        label="Rejected leaf"
        onReturn={returnToOwner}
        returnLabel="Back to owner"
      >
        <RejectedLeaf />
      </LazyWorkspaceBoundary>
    </>);

    const error = await screen.findByRole("alert");
    expect(screen.getByRole("heading", { name: "Primary research remains mounted" }))
      .toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "This workspace could not be loaded" }))
      .toHaveFocus();
    expect(error).toHaveTextContent("No backend or provider request was sent");
    expect(error).not.toHaveTextContent("private.invalid");
    expect(error).not.toHaveTextContent("secret-chunk-name");
    expect(error).not.toHaveTextContent("stack-detail");

    fireEvent.click(screen.getByRole("button", { name: "Back to owner" }));
    expect(returnToOwner).toHaveBeenCalledTimes(1);
    consoleError.mockRestore();
  });
});
