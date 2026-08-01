import type { ConfirmedGameIdentity } from "./gameIdentity";

export interface ManualIntakeConfirmedIdentityInstance {
  confirmationEpoch: number;
  identity: ConfirmedGameIdentity;
}

export interface ManualIntakeWorkspaceAssociation {
  confirmationEpoch: number;
  title: string;
  panelRevision: number;
}

export type ManualIntakeWorkspaceScopeState =
  | { kind: "empty" }
  | { kind: "unbound" }
  | {
    kind: "current";
    association: ManualIntakeWorkspaceAssociation;
    identity: ManualIntakeConfirmedIdentityInstance;
  }
  | { kind: "previous"; association: ManualIntakeWorkspaceAssociation }
  | {
    kind: "association_review_required";
    association: ManualIntakeWorkspaceAssociation | null;
    identity: ManualIntakeConfirmedIdentityInstance;
  };

interface ManualIntakeCandidateCounts {
  competitors: number;
  feedback: number;
}

export function manualIntakeWorkspaceCandidateCount(
  counts: ManualIntakeCandidateCounts
): number {
  return counts.competitors + counts.feedback;
}

export function manualIntakeAssociationForIdentity(
  identity: ManualIntakeConfirmedIdentityInstance
): ManualIntakeWorkspaceAssociation {
  return {
    confirmationEpoch: identity.confirmationEpoch,
    title: identity.identity.title,
    panelRevision: identity.identity.revision
  };
}

export function manualIntakeAssociationIsCurrent(
  association: ManualIntakeWorkspaceAssociation | null,
  identity: ManualIntakeConfirmedIdentityInstance | null
): boolean {
  return association !== null && identity !== null &&
    association.confirmationEpoch === identity.confirmationEpoch;
}

export function manualIntakeAssociationAfterCandidateCommit(
  previousCounts: ManualIntakeCandidateCounts,
  nextCounts: ManualIntakeCandidateCounts,
  association: ManualIntakeWorkspaceAssociation | null,
  identity: ManualIntakeConfirmedIdentityInstance | null
): ManualIntakeWorkspaceAssociation | null {
  const previousCount = manualIntakeWorkspaceCandidateCount(previousCounts);
  const nextCount = manualIntakeWorkspaceCandidateCount(nextCounts);
  if (nextCount === 0) return null;
  if (previousCount === 0) {
    return identity ? manualIntakeAssociationForIdentity(identity) : null;
  }
  return association;
}

export function deriveManualIntakeWorkspaceScopeState(
  counts: ManualIntakeCandidateCounts,
  association: ManualIntakeWorkspaceAssociation | null,
  identity: ManualIntakeConfirmedIdentityInstance | null
): ManualIntakeWorkspaceScopeState {
  if (manualIntakeWorkspaceCandidateCount(counts) === 0) return { kind: "empty" };
  if (association && identity && manualIntakeAssociationIsCurrent(association, identity)) {
    return { kind: "current", association, identity };
  }
  if (identity) {
    return { kind: "association_review_required", association, identity };
  }
  if (association) return { kind: "previous", association };
  return { kind: "unbound" };
}
