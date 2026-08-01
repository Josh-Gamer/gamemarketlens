import { describe, expect, it } from "vitest";

import type { ConfirmedGameIdentity } from "./gameIdentity";
import {
  deriveManualIntakeWorkspaceScopeState,
  manualIntakeAssociationAfterCandidateCommit,
  manualIntakeAssociationForIdentity,
  type ManualIntakeConfirmedIdentityInstance,
  type ManualIntakeWorkspaceAssociation
} from "./manualIntakeWorkspaceScope";

function identity(
  confirmationEpoch: number,
  title = "Synthetic Game",
  revision = confirmationEpoch
): ManualIntakeConfirmedIdentityInstance {
  const confirmed: ConfirmedGameIdentity = {
    title,
    confirmationKind: "analyst_supplied",
    revision
  };
  return { confirmationEpoch, identity: confirmed };
}

const empty = { competitors: 0, feedback: 0 };
const oneCompetitor = { competitors: 1, feedback: 0 };
const pair = { competitors: 1, feedback: 1 };

describe("Manual Intake workspace scope transitions", () => {
  it("derives Empty for zero candidates", () => {
    expect(deriveManualIntakeWorkspaceScopeState(empty, null, identity(1)))
      .toEqual({ kind: "empty" });
  });

  it("associates the first candidate with the exact current confirmation instance", () => {
    const current = identity(4);
    const association = manualIntakeAssociationAfterCandidateCommit(
      empty,
      oneCompetitor,
      null,
      current
    );
    expect(association).toEqual({ confirmationEpoch: 4, title: "Synthetic Game", panelRevision: 4 });
    expect(deriveManualIntakeWorkspaceScopeState(oneCompetitor, association, current).kind)
      .toBe("current");
  });

  it("leaves the first candidate Unbound without a confirmed identity", () => {
    const association = manualIntakeAssociationAfterCandidateCommit(
      empty,
      oneCompetitor,
      null,
      null
    );
    expect(association).toBeNull();
    expect(deriveManualIntakeWorkspaceScopeState(oneCompetitor, association, null).kind)
      .toBe("unbound");
  });

  it("does not silently bind a nonempty Unbound workspace", () => {
    expect(manualIntakeAssociationAfterCandidateCommit(
      oneCompetitor,
      pair,
      null,
      identity(2)
    )).toBeNull();
  });

  it("preserves a stale association when more candidates are added", () => {
    const previous = manualIntakeAssociationForIdentity(identity(1, "Game A"));
    expect(manualIntakeAssociationAfterCandidateCommit(
      oneCompetitor,
      pair,
      previous,
      identity(2, "Game B")
    )).toBe(previous);
  });

  it("clears the association when the final candidate is removed", () => {
    const association = manualIntakeAssociationForIdentity(identity(1));
    expect(manualIntakeAssociationAfterCandidateCommit(
      oneCompetitor,
      empty,
      association,
      identity(1)
    )).toBeNull();
  });

  it("keeps objective-independent identity instances current", () => {
    const current = identity(3);
    const association = manualIntakeAssociationForIdentity(current);
    expect(deriveManualIntakeWorkspaceScopeState(pair, association, current).kind)
      .toBe("current");
  });

  it("requires review for the same title under a new confirmation epoch", () => {
    const association = manualIntakeAssociationForIdentity(identity(5, "Same Title", 1));
    expect(deriveManualIntakeWorkspaceScopeState(
      pair,
      association,
      identity(6, "Same Title", 2)
    ).kind).toBe("association_review_required");
  });

  it("does not let reused panel revision and title restore an association", () => {
    const association: ManualIntakeWorkspaceAssociation = {
      confirmationEpoch: 7,
      title: "Same Title",
      panelRevision: 1
    };
    expect(deriveManualIntakeWorkspaceScopeState(
      pair,
      association,
      identity(8, "Same Title", 1)
    ).kind).toBe("association_review_required");
  });

  it("treats restored candidates as Unbound when association is deliberately omitted", () => {
    expect(deriveManualIntakeWorkspaceScopeState(pair, null, null).kind).toBe("unbound");
  });
});
