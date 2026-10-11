/** Current execution and fees retain missing records and unknown actual charges. */
import { envelopeGuard, instant, utc } from "./bffWire";
import { nonzeroId } from "./administrationIncidentWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import { arrayOf, bool, checked, count, nullable, objectOf, oneOf, type Decoded } from "./administrationSnapshotWire";

export const stageName = oneOf("extraction", "synthesis", "translation");
const feeStage = checked(objectOf({
  stage: stageName,
  state: oneOf("reserved", "dispatched", "settled", "released", "completed", "failed_before_dispatch", "failed_after_settlement", "uncertain"),
  reserved_units: count, actual_units: nullable(count), held_units: count
}), value => {
  const held = ["reserved", "dispatched", "uncertain"].includes(value.state);
  return value.reserved_units > 0 && value.held_units === (held && value.actual_units === null ? value.reserved_units : 0) &&
    (value.actual_units === null || value.actual_units <= value.reserved_units) &&
    (!["settled", "completed", "failed_after_settlement"].includes(value.state) || value.actual_units !== null) &&
    (!["reserved", "dispatched", "released", "failed_before_dispatch"].includes(value.state) || value.actual_units === null);
});
const queue = checked(objectOf({
  state: oneOf("waiting", "ready", "running", "recovering", "finished", "cancelled", "expired"),
  created_at: utc, deadline: utc, finished_at: nullable(utc)
}), value => instant(value.deadline)! > instant(value.created_at)! &&
  ["finished", "cancelled", "expired"].includes(value.state) === (value.finished_at !== null) &&
  (value.finished_at === null || instant(value.finished_at)! >= instant(value.created_at)!));
const remote = checked(objectOf({
  stage: stageName, status: oneOf("unknown", "queued", "in_progress", "completed", "failed", "incomplete", "cancelled"),
  created_at: utc, updated_at: utc
}), value => instant(value.updated_at)! >= instant(value.created_at)!);
const isolation = checked(objectOf({
  held_at_isolation: count, isolated_at: utc, remote_status_known_at: nullable(utc)
}), value => value.remote_status_known_at === null || instant(value.remote_status_known_at)! >= instant(value.isolated_at)!);
const operation = checked(objectOf({
  operation_kind: oneOf("research", "translation", "strategy"), operation_id: nonzeroId,
  ledger: nullable(objectOf({ slot_released: bool, stages: arrayOf(feeStage, 2, 1) })),
  queue: nullable(queue), remote: arrayOf(remote, 2), isolation: nullable(isolation)
}), value => {
  const stages = value.operation_kind === "translation" ? ["translation"] : ["extraction", "synthesis"];
  return (value.ledger === null || value.ledger.stages.map(item => item.stage).join() === stages.join()) &&
    new Set(value.remote.map(item => item.stage)).size === value.remote.length &&
    value.remote.every(item => stages.includes(item.stage));
});
export const isOperationState = checked(objectOf({
  incident_id: nonzeroId, owner_user_id: nonzeroId, observed_at: utc,
  basis: oneOf("current_operation_records"), operations: arrayOf(operation, 3)
}), value => value.operations.every((item, index, all) =>
  (index === 0 || all[index - 1].operation_kind + all[index - 1].operation_id < item.operation_kind + item.operation_id) &&
  item.remote.every(observation => instant(observation.updated_at)! <= instant(value.observed_at)!)));
export type OperationState = Decoded<typeof isOperationState>;
export function operationEnvelope(incidentId: string, ownerId: string) {
  return envelopeGuard(checked(isOperationState, value =>
    value.incident_id === incidentId && value.owner_user_id === ownerId), ADMINISTRATION_ERRORS);
}
