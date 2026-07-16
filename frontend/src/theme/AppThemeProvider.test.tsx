import { render, screen } from "@testing-library/react";
import { useTheme } from "@mui/material/styles";
import { describe, expect, it } from "vitest";

import { StatusChip } from "../components/StatusChip";
import { AppThemeProvider } from "./AppThemeProvider";

function ThemeProbe() {
  const theme = useTheme();
  return (
    <output
      aria-label="Theme contract"
      data-button-variant={theme.components?.MuiButton?.defaultProps?.variant}
      data-css-variables={String(Boolean(theme.vars))}
    >
      {theme.palette.primary.main}|{theme.palette.background.default}|{theme.breakpoints.values.md}
    </output>
  );
}

describe("AppThemeProvider", () => {
  it("provides the approved semantic theme contract to MUI primitives", () => {
    render(
      <AppThemeProvider>
        <ThemeProbe />
        <StatusChip label="Stable" tone="success" />
      </AppThemeProvider>
    );

    const probe = screen.getByRole("status", { name: "Theme contract" });
    expect(probe).toHaveTextContent("#24535d|#edf1ef|980");
    expect(probe).toHaveAttribute("data-button-variant", "outlined");
    expect(probe).toHaveAttribute("data-css-variables", "true");
    expect(screen.getByText("Stable")).toBeInTheDocument();
  });
});
