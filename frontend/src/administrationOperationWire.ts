/** Current execution and fees retain missing records and unknown actual charges. */
import { envelopeGuard, instant, utc } from "./bffWire";
import { nonzeroId } from "./administrationIncidentWire";
import { ADMINISTRATION_ERRORS } from "./administrationWire";
import { arrayOf, bool, checked, count, nullable, objectOf, oneOf, type Decoded } from "./administrationSnapshotWire";

export const stageName = oneOf("extraction", "synthesis", "translation");
const disposition = checked(objectOf({
  request_id: nonzeroId, revision: count, action: oneOf("close", "reinstate"),
  original_units: count, changed_at: utc
}), value => value.revision >= 1 && value.revision <= 1000 && value.original_units > 0 &&
  (value.revision % 2 === 1) === (value.action === "close"));
const feeFields = {
  stage: stageName,
  state: oneOf("reserved", "dispatched", "settled", "released", "completed", "failed_before_dispatch", "failed_after_settlement", "uncertain"),
  reserved_units: count, actual_units: nullable(count), held_units: count
};
const legacyFee = objectOf(feeFields);
const auditedFee = objectOf({ ...feeFields, risk_disposition: nullable(disposition) });
type FeeStage = Decoded<typeof legacyFee> & { risk_disposition?: Decoded<typeof disposition> | null };
const feeStage = checked((value: unknown): value is FeeStage => legacyFee(value) || auditedFee(value), value => {
  const held = ["reserved", "dispatched", "uncertain"].includes(value.state);
  const receipt = value.risk_disposition;
  if (receipt && (receipt.original_units !== value.reserved_units || value.stage !== "extraction" ||
      !["dispatched", "settled"].includes(value.state))) return false;
  const effective = receipt?.action === "close" ? 0 : value.reserved_units;
  return value.reserved_units > 0 && value.held_units === (held && value.actual_units === null ? effective : 0) &&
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
  operation_kind: oneOf("research", "translation", "strategy", "news"), operation_id: nonzeroId,
  ledger: nullable(objectOf({ slot_released: bool, stages: arrayOf(feeStage, 2, 1) })),
  queue: nullable(queue), remote: arrayOf(remote, 2), isolation: nullable(isolation)
}), value => {
  const stages = value.operation_kind === "translation" ? ["translation"] : ["extraction", "synthesis"];
  return (value.ledger === null || value.ledger.stages.map(item => item.stage).join() === stages.join()) &&
    new Set(value.remote.map(item => item.stage)).size === value.remote.length &&
    value.remote.every(item => stages.includes(item.stage)) &&
    (value.ledger === null || value.ledger.stages.every(stage => !stage.risk_disposition ||
      value.operation_kind === "research" && value.ledger!.slot_released));
});
export const isOperationState = checked(objectOf({
  incident_id: nonzeroId, owner_user_id: nonzeroId, observed_at: utc,
  basis: oneOf("current_operation_records"), operations: arrayOf(operation, 3)
}), value => value.operations.every((item, index, all) =>
  (index === 0 || all[index - 1].operation_kind + all[index - 1].operation_id < item.operation_kind + item.operation_id) &&
  item.remote.every(observation => instant(observation.updated_at)! <= instant(value.observed_at)!) &&
  (item.ledger === null || item.ledger.stages.every(stage => !stage.risk_disposition ||
    instant(stage.risk_disposition.changed_at)! <= instant(value.observed_at)!))));
export type OperationState = Decoded<typeof isOperationState>;
export function operationEnvelope(incidentId: string, ownerId: string) {
  return envelopeGuard(checked(isOperationState, value =>
    value.incident_id === incidentId && value.owner_user_id === ownerId), ADMINISTRATION_ERRORS);
}
