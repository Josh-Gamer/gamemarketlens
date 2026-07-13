import type {
  CustomFormValues,
  ProjectDetail,
  ProjectInputReviewMetadata,
  ProjectRunRecord,
  SavedProjectContextHandoff
} from "./types";

const MISSING_STORED_VALUES = new Set([
  "Not supplied by custom upload",
  "Not supplied by project persistence service"
]);

function mapStoredScalar(value: string): string {
  return MISSING_STORED_VALUES.has(value) ? "" : value;
}

function compareRunsNewestFirst(left: ProjectRunRecord, right: ProjectRunRecord): number {
  const createdAtOrder = right.created_at.localeCompare(left.created_at);
  return createdAtOrder || right.run_id.localeCompare(left.run_id);
}

export function mapSavedProjectValues(project: ProjectDetail): CustomFormValues {
  const platforms = project.context.platforms.filter(
    (platform) => platform !== "" && !MISSING_STORED_VALUES.has(platform)
  );
  return {
    title: project.title,
    target_market: mapStoredScalar(project.context.target_market),
    platforms: platforms.join("; "),
    genre: mapStoredScalar(project.context.genre),
    audience: mapStoredScalar(project.context.audience),
    business_question: mapStoredScalar(project.context.business_question)
  };
}

export function latestHistoricalReview(project: ProjectDetail): ProjectInputReviewMetadata | null {
  const latestRun = [...project.runs].sort(compareRunsNewestFirst)[0];
  return latestRun?.input_review_metadata ?? null;
}

export function buildSavedProjectContextHandoff(
  project: ProjectDetail,
  handoffId: number
): SavedProjectContextHandoff {
  return {
    handoffId,
    projectId: project.project_id,
    projectTitle: project.title,
    values: mapSavedProjectValues(project),
    historicalReview: latestHistoricalReview(project)
  };
}