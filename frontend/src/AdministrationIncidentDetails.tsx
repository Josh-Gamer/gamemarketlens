import { useMemo } from "react";
import type { AccountSession } from "./accountSession";
import type { IncidentSummary } from "./administrationIncidentWire";
import { operationEnvelope } from "./administrationOperationWire";
import { admissionEnvelope } from "./administrationAdmissionWire";
import { AdministrationReadPanel } from "./AdministrationReadPanel";
import { AdministrationOperationView } from "./AdministrationOperationView";
import { AdministrationAdmissionView } from "./AdministrationAdmissionView";
import { AdministrationTimeline } from "./AdministrationTimeline";
import { AdministrationAttention } from "./AdministrationAttention";
import { AdministrationManualRecovery } from "./AdministrationManualRecovery";
import { AdministrationWebAccounting } from "./AdministrationWebAccounting";

export function AdministrationIncidentDetails({ account, denied, incident, onAcknowledged, notificationMode = false }: {
  account: AccountSession; denied: () => void; incident: IncidentSummary; notificationMode?: boolean;
  onAcknowledged: (incidentId: string, revision: number) => void;
}) {
  const incidentId = incident.incident_id, ownerId = incident.owner_user_id;
  const operation = useMemo(() => operationEnvelope(incidentId, ownerId), [incidentId, ownerId]);
  const admission = useMemo(() => admissionEnvelope(incidentId, ownerId), [incidentId, ownerId]);
  return <>
    {!notificationMode && <AdministrationAttention account={account} denied={denied} incidentId={incidentId} ownerId={ownerId} onAcknowledged={onAcknowledged} />}
    <AdministrationReadPanel account={account} denied={denied} operation="administrationOperation"
      guard={operation} body={{ incident_id: incidentId }} title="Execution and fees">
      {value => <><AdministrationOperationView value={value} />
        <AdministrationManualRecovery account={account} denied={denied} operation={value} /></>}
    </AdministrationReadPanel>
    <AdministrationReadPanel account={account} denied={denied} operation="administrationAdmission"
      guard={admission} body={{ incident_id: incidentId }} title="Account admission">
      {value => <AdministrationAdmissionView value={value} />}
    </AdministrationReadPanel>
    <AdministrationTimeline account={account} denied={denied} incidentId={incidentId} ownerId={ownerId} />
    <AdministrationWebAccounting account={account} denied={denied} ownerId={ownerId} />
  </>;
}
