import { keys, record, uuid } from "./bffWire";
import { scopedFinalOutcome } from "./scopedFinalOutcome";

export interface PairedStatus { state: string; ordinal: number; operation: string }
const hash = (v: unknown) => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
const locales = ["en", "zh-CN", "zh-TW"] as const;
function edition(value: unknown, language: string) {
  return record(value) && value.language === language &&
    hash(value.edition_sha256) && Array.isArray(value.units) && value.units.length <= 144 &&
    value.units.every(u => record(u) && typeof u.unit_id === "string" &&
      hash(u.original_sha256) && Array.isArray(u.fact_ids) &&
      u.fact_ids.every(ref => typeof ref === "string" && ref.length <= 160));
}
const studyEvidence = {
  "claim-a0367c894c6d": ["fact-9da7e5c41b99"],
  "claim-33f4e99ac871": ["fact-37dd5313fde4"],
  "finding-4": ["e-0-fact-9da7e5c41b99", "e-0-fact-37dd5313fde4", "e-history-subject-0", "e-profile-igdb-1951-projection_limitations"],
};

function checkedRevisions(value: unknown) {
  if (!record(value) || !hash(value.revision_sha256) || !record(value.rewrites) || !record(value.decisions)) return false;
  const { rewrites, decisions } = value;
  if (Object.keys(rewrites).length !== 3 || Object.keys(decisions).length !== 3) return false;
  return Object.entries(studyEvidence).every(([key, refs]) => {
    const wording = rewrites[key], votes = decisions[key];
    if (!record(wording) || !record(votes) || Object.keys(wording).length !== 3 || Object.keys(votes).length !== 3) return false;
    return locales.every(lang => {
      const vote = votes[lang], reading = wording[lang];
      return typeof reading === "string" && reading.trim().length > 0 && reading.length <= 4000 &&
        record(vote) && (vote.verdict === "accept" || vote.verdict === "exclude") &&
        typeof vote.reason === "string" && vote.reason.trim().length > 0 &&
        Array.isArray(vote.evidence_ids) && vote.evidence_ids.length === refs.length &&
        refs.every(ref => Array.isArray(vote.evidence_ids) && vote.evidence_ids.includes(ref));
    });
  });
}

export function pairedOutcome(input: unknown): input is PairedStatus {
  return checkPaired(input, false);
}

const cohortOperations = [
  "add48c3b-f0c5-5c07-843c-02381e4d6f0e",
  "e7cc060c-9c40-5ad7-b458-0398f55d8fc0",
  "49ca6dbf-dc40-5b47-bc37-4281925d9c29",
  "549d489f-9f9b-5e71-9ff6-79656cfc498a",
  "bb3f2159-e2ea-527f-8d6c-c2382af566b6",
  "70dac889-5af5-5eb0-ab3e-217f2ad8695f",
  "bd9b4cac-3399-55f6-8dd4-5037c2b9b490",
  "d8448658-3c08-5f40-b660-fdd0e3b64f3d",
  "5d184d7a-07c8-5522-bd23-12080cfecc7f",
  "78cd7f7b-6cbf-5031-9ad6-ebd005385cef",
  "eff5b708-4f31-5ef2-a872-df1530c07b42",
  "32d616a4-2315-5e66-be0d-7e86c97b5c69",
  "5450fdae-31b5-5792-bd71-926b4b46346e",
  "bf298b2d-7f9b-58ac-a7c9-c142dff5b674",
  "424e44fd-ee60-59fe-835a-244bb15d53e7",
  "3ab14bdf-dc2d-5424-a2d5-33339d467883",
  "89802ddf-cae1-53c0-b28d-644b1e47349e",
  "0d1deb69-f670-5f10-a702-36775766cc58",
] as const;
const cohortManifest = "4de97beffb1cb5be56af8e03aef38179000c8eafa1ceb8b7a56bba84294c1e58";
const valleyTrial = {
  manifest: "95343ca2dddc2d6dd8bc7c2fae3b62712ae9d548d5ac19ec4099bb3d9102c1a7",
  operations: ["2f12984b-c5de-5d89-88e1-27577e1eddac", "c560f3d1-66ef-5045-bded-82b1f792f8f9",
    "ed6aed8f-593d-5b77-baeb-23611c030d15", "a6979695-6900-5f55-92d9-12e689809ace",
    "d478688e-4a26-55c6-b558-d7aba87aa4d1", "efcc6da0-2af7-598c-a3e3-62c29f749352"],
} as const;

const firstEditionManifest = "d3824959a55f1749ef4a53d8991d8c10061f9094ece938020c8a38ba8315db29";
const firstEditionOperations = [
  "64fe9a44-7a59-559b-b5ab-63f26290c24e",
  "12cfda2c-5ebd-5d46-957b-b9cf965f656b",
  "8c2f971c-d126-522d-a858-99c9b60bd611",
  "4ad89112-6f11-550b-bfe5-9ea0fcc207bb",
  "beb388f1-aaa9-5392-8bbc-d7af6f862fcb",
  "c2a9ebb6-0a14-5d04-ab3d-1665cd0b44cb",
  "b495a311-4829-5c85-8c43-c4d95e92087a",
  "dbe7f4ff-a0d8-5778-bbdc-d0782216485c",
  "93541457-fefa-511c-8cc3-e6ecf374283b",
  "11b922e4-5692-5647-ae5d-3c2011ced6cc",
  "fa86dc19-8767-55dd-971f-106e5f082478",
  "2952df4a-ee83-561e-a4c5-19c0740d48c1",
  "1b5b9e7f-c1b4-5089-8ba2-5f53ad9d56ca",
  "2c53f901-98a3-589e-aa56-39e3a2683e84",
  "fa18b669-3539-5809-a897-ce1bb3b491bc",
  "de624c50-271e-50f6-83f6-8bd74af47c3a",
  "1403a22d-ac61-5b5b-9ebe-ae1abc7c81b7",
  "91a8160b-e795-540b-9c17-2f6793c370df",
] as const;

const remainingEditionManifest = "86b4c0f956316c6f5f909f7490078b440065540675483df8d8689399e5f05674";
const remainingOperations = [
  "cc5cff6b-05ab-5780-9ba1-d92ab2dc4618", "7d587260-cb7a-5103-b2ed-45493914394f",
  "2ba2772b-2723-59d4-8b5a-269e41572203", "469bb241-9a6a-5b03-a5f0-7324c01c4836",
  "60a53545-cbfa-51c1-9f3a-6b44895976f1", "ce1ea962-6b3c-5266-8726-c574695420c1",
  "b30e30a1-2f01-54ab-9253-83e1c9c4ad90", "f8267656-0d8f-529e-8b30-1b6696926bdb",
  "b3f8274e-27a5-5d4f-82c0-4b3e87638276", "b0a9bad6-05d1-59bd-b808-e59d67dcfb0f",
  "30fab989-7ed3-5a5a-abf9-bfa8e55a2d71", "78f43663-95ec-5ae5-8307-f73e4e43133c",
] as const;

const blindOperations = [
  "cb248d08-1bc9-52b0-89c4-7f88c1059933", "61f5e350-7e26-55c9-aa94-1102f96bf9ec",
  "f23deee2-07c0-5053-8f9f-81a5d7372b8d", "2510fdc3-e285-5bf8-a463-57f302fea035",
  "a54adede-c544-576b-99f0-17e09a520e6a", "6e2f2671-debb-5303-ba02-d8aa0e95d258",
  "0e7b11a8-317b-5ee6-a614-3cd5ca19698e", "dfd72938-b1e9-53d1-8b32-1a9a69c2a541",
  "d76deabd-244d-5935-9f5d-f083dbb5eeda", "d1e06ef8-6376-59a2-890b-6bc0e2ea96c4",
  "b7403edf-1093-51ea-bd16-bfe153323d16", "07dec947-fa11-5106-a107-b51744f142f3",
  "c837fdf3-edd5-5d80-a423-887db78c30ff", "e0bc1dc8-96c7-5e7a-a42e-7d91ab5bc1ea",
] as const;
const blindRoot = "351dde0a57a799ab92d43ee32160001d86b7ee82ee3f07fd9b99b360b4165fec";
const firstRequest = { 195: "f25d66028ab8d1a209a1ee47f33b5fd4d263b9b4fc676caae8c1f56aa7a04f93", 201: "8b271b55b62ade764fe352ac021bad63452a64440df878d2c0293897aec7c4c9" };

const repairOperations = [
  "009f0927-d880-5f65-9322-8b472b21bee6",
  "fd254e64-f159-54ab-982b-027e1c47ad5f",
  "0dd62fa0-298d-5ad6-9286-db7446fa27dc",
  "ef478bf7-9e98-5595-a570-9e85aa038401",
  "b0fe5cd5-9219-594e-a1db-2a7476a7aea3",
  "244c97b3-5a3b-58d3-bc8c-22ceba315942",
  "31ca0871-d291-5c37-8fdc-e88030b8c2ff",
  "970ee49e-0cb7-590a-9f2d-681cf11c20b3",
] as const;

const editionScopeOperations = [
  "0cb75960-2da1-5d6e-a1f5-16607373ad74",
  "de55f426-a794-5714-ba31-3e11c9979bf1",
  "e1674148-9715-5c66-8db2-76ef67709606",
  "1225d0cc-e714-561b-9054-44fd3f4a3b86",
] as const;

const firstDeliveryOperations = [
  "b9c3f3d6-d3f4-5e9c-b865-563147d03cc1",
  "5a4d1224-fa83-5ba1-8e05-2b54a2959f55",
  "8c4057be-f717-59d8-bc86-3f8e468b73f3",
  "4bc1ec1e-3711-5a39-84de-40920460fe57",
  "b388de19-cf35-5136-83ec-9043814c2d59",
  "acece2e4-54d6-5f2a-8151-34c35536b938",
  "cbf68474-8d1e-54f6-b929-cf817c7ae0ad",
  "00e9dd9f-8d7c-5432-b8d3-60d888e05c4a",
  "2799b732-6dc4-548d-9efb-519da8a3f40b",
  "0f33eb8d-9355-5cc3-b7ce-41bde3b5f400",
  "0cbf6bdd-e05b-5f1a-a250-3f74a6686c3b",
  "091e8123-2c21-5cf0-847a-5fe1eeb35889",
  "39e3c842-1b3b-586d-ab5d-06b18926b594",
  "ff8033b3-ca6e-52b1-a1bb-97383bb6b492",
  "7b5a6f9a-5350-53a2-a180-464adab723e2",
  "e5185078-f22c-5824-a79d-2aa894d6f2a1",
  "bf788a26-6eca-5771-9b56-63f7addfc776",
  "f54d43bb-0226-53e2-85a1-8428684c4124",
] as const;

function firstDeliveryOutcome(value: Record<string, unknown>, ordinal: number) {
  if (ordinal >= 247) {
    const start = ordinal === 247 ? 0 : 9;
    return keys(value, ["state", "ordinal", "operation", "request_sha256", "parent_sha256"]) &&
      value.state === "prepared" && value.operation === firstDeliveryOperations[start] &&
      hash(value.request_sha256) && value.parent_sha256 === "ca46838dc3ac5d1126a15496b2bb2b31db12d2baed5d7ac575dac1ca249d2214";
  }
  if (value.operation !== firstDeliveryOperations[ordinal - 229] || !knownFollowupFields(value)) return false;
  if (value.state === "closed") return true;
  if (value.state !== "settled") return pendingFollowup(value);
  const start = ordinal < 238 ? 229 : 238;
  const position = ordinal - start;
  const revision = [3, 5, 7].includes(position);
  const actual = value.actual_nano_usd;
  if (!hash(value.request_sha256) || !hash(value.response_sha256) || !hash(value.parsed_sha256) ||
    typeof actual !== "number" || !Number.isSafeInteger(actual) || actual < 0 ||
    actual > (revision ? 255_076_000 : 242_788_000)) return false;
  if (value.verdict === "invalid") return value.next_ordinal === null;
  if (value.verdict !== "usable") return false;
  if (position < 2) return value.next_ordinal === ordinal + 1;
  if (value.next_ordinal === null || (revision && value.next_ordinal === ordinal + 1)) return true;
  return [3, 5, 7].some(i => start + i > ordinal && value.next_ordinal === start + i);
}

const repairGrants = {
  afterFinal: { first: 211, preview: 219, operations: repairOperations,
    root: "95ae5a2cac360100caea9c2a92184cad68f7a8c683afcb6edb930d4f3ad060bc", reviewRequired: false },
  editionScope: { first: 223, preview: 227, operations: editionScopeOperations,
    root: "810915d4b8d639e51fa65efa5e2622b877d11642a041097d6126bedf38903be5", reviewRequired: false },
  savedReading: { first: 249, preview: 251, operations: ["aa56134a-dedd-59b7-9a99-1dc9cb8867cd", "ac42a116-e041-5c84-a19e-f7cf4ad2f55a"],
    root: "46fe5a4bdf57f55ea8dff8e6ca049a667453070750995e08a9992d185e33cf3d", reviewRequired: true },
  savedReadingContinuation: { first: 252, preview: 254, operations: ["81b65bd5-539c-5361-b56e-0e8e6a218259", "d9e71fc5-3c75-564d-8f80-075f230bb944"],
    root: "470ca0717bbe580fdb1865bdbe1e15b6d390c1188f22280517310015780d9426", reviewRequired: true },
  verifiedReading: { first: 255, preview: 257, operations: ["af60042a-61a2-56bb-9af5-2ab98fb05a36", "9ad5f48c-4a9e-5b15-ae78-3c47f995a968"],
    root: "a2ee48732a84f1b7f743b5eec294532e552b83496f4389c9c41deac96f8fb629", reviewRequired: true },
  readingRecovery: { first: 258, preview: 260, operations: ["06741c5d-71f3-5457-a464-762f1949a5b5", "448e5ae6-fc53-5350-9b1e-bf4ff4d30dc1"],
    root: "80ca2c6a6a5a3ff972b515bcef51917df6762217e683a7ac5bce32974f2c86f2", reviewRequired: true },
} as const;

function repairOutcome(value: Record<string, unknown>, ordinal: number, grant: typeof repairGrants[keyof typeof repairGrants]) {
  const { first, preview, operations, root } = grant;
  if (ordinal >= preview) {
    return keys(value, ["state", "ordinal", "operation", "request_sha256", "parent_sha256"]) &&
      value.state === "prepared" && value.operation === operations[(ordinal - preview) * 2] &&
      hash(value.request_sha256) && value.parent_sha256 === root;
  }
  if (value.operation !== operations[ordinal - first] || !knownFollowupFields(value)) return false;
  if (value.state === "closed") return true;
  if (value.state !== "settled") return pendingFollowup(value);
  const revision = (ordinal - first) % 2 === 0;
  const actual = value.actual_nano_usd;
  return hash(value.request_sha256) && hash(value.response_sha256) && hash(value.parsed_sha256) &&
    typeof actual === "number" && Number.isSafeInteger(actual) && actual >= 0 &&
    actual <= (revision ? 255_076_000 : 242_788_000) &&
    ((value.verdict === "invalid" && value.next_ordinal === null) ||
      (value.verdict === "usable" && ((value.next_ordinal === null && (!revision || !grant.reviewRequired)) ||
        (revision && value.next_ordinal === ordinal + 1))));
}

function blindOutcome(value: Record<string, unknown>, ordinal: number) {
  if (ordinal === 209 || ordinal === 210) {
    const stage = ordinal === 209 ? 195 : 201;
    return keys(value, ["state", "ordinal", "operation", "request_sha256", "parent_sha256"]) &&
      value.state === "prepared" && value.operation === blindOperations[stage - 195] &&
      value.request_sha256 === firstRequest[stage] && value.parent_sha256 === blindRoot;
  }
  if (value.operation !== blindOperations[ordinal - 195]) return false;
  if ((ordinal === 195 || ordinal === 201) && value.state !== "closed" && value.request_sha256 !== firstRequest[ordinal]) return false;
  if (ordinal === 201 || ordinal === 202) {
    if (!knownFollowupFields(value)) return false;
    if (value.state === "closed") return true;
    if (value.state !== "settled") return pendingFollowup(value);
    const actual = value.actual_nano_usd;
    return hash(value.request_sha256) && hash(value.response_sha256) && hash(value.parsed_sha256) &&
      typeof actual === "number" && Number.isSafeInteger(actual) && actual >= 0 &&
      actual <= (ordinal === 201 ? 242_788_000 : 236_644_000) &&
      ((value.verdict === "invalid" && value.next_ordinal === null) ||
        (value.verdict === "usable" && value.next_ordinal === ordinal + 1));
  }
  const start = ordinal < 201 ? 195 : 203;
  return cohortOutcome(value, ordinal, start, blindOperations.slice(start - 195, start - 195 + 6));
}

function knownFollowupFields(value: Record<string, unknown>) {
  return Object.keys(value).every(key =>
    ["state", "ordinal", "operation", "request_sha256", "response_sha256", "parsed_sha256",
      "provider_status", "verdict", "next_ordinal", "actual_nano_usd"].includes(key));
}

function pendingFollowup(value: Record<string, unknown>) {
  return hash(value.request_sha256) && ["reserved", "bound", "already_invoked",
    "unknown_dispatch", "usage_unknown", "unattributed_response"].includes(String(value.state));
}

function cohortOutcome(value: Record<string, unknown>, ordinal: number, start: number, operations: readonly string[]) {
  const step = ordinal - start;
  if (value.operation !== operations[step] || !knownFollowupFields(value)) return false;
  if (value.state === "closed") return true;
  if (value.state !== "settled") return pendingFollowup(value);
  if (!hash(value.response_sha256) || !hash(value.parsed_sha256) || !["usable", "invalid"].includes(String(value.verdict))) return false;
  // The last node can return its ledger binding without repeating the supplier read.
  if (!("request_sha256" in value) && !("actual_nano_usd" in value)) {
    return step === 5 && value.next_ordinal === null && !("provider_status" in value);
  }
  const cap = [236_644_000, 247_396_000, 236_644_000, 242_788_000, 242_788_000, 242_788_000][step];
  const actual = value.actual_nano_usd;
  if (!hash(value.request_sha256) || typeof actual !== "number" || !Number.isSafeInteger(actual) ||
      actual < 0 || actual > cap) return false;
  if (value.verdict === "invalid") return value.next_ordinal === null;
  if (value.next_ordinal === null) return [0, 2, 5].includes(step);
  return step === 0 ? value.next_ordinal === start + 1 || value.next_ordinal === start + 3 :
    step < 5 && value.next_ordinal === ordinal + 1;
}

const coverageRoot = "d1aa176fe28d1c9123f91f38505afcfa2f5acc19ec0bd4782b08aa60f10d6980";
const coverageGrants = [
  { first: 262, preview: 261, request: "da7db1ffe48b4cad9481aaf633ac1e53c20a672994303f2a4377274a0e8c5c1c", operations: [
    "373e561f-f791-58e1-8fbf-7976da9f90cd",
    "5dfdf9ba-1f00-569d-8443-57e7fc348c35",
    "481c05a2-c175-580b-b705-48d74e325cdc",
    "3bb91c7b-ccca-5756-b2cc-8c241329e864",
    "73161083-ccad-58ea-9a97-4fb24fb40132",
    "4491c8a5-b8a1-580f-931e-54cf8f90cbee",
    "699a37b1-32e9-58e9-be79-493236fee53f",
    "9a584818-6259-58c7-9f4d-f21d0f8454b1",
    "4119328f-5746-529d-80e5-1209e527b392",
    "0d1f7a89-e448-586a-89ff-24940c0138b9",
    "d433bc44-b436-58fa-b78e-d5fcc74c0c16",
    "9aa3ab7a-4eb2-5475-b82a-6856e9aad3aa",
  ] },
  { first: 274, preview: 286, request: "ebd369b266baf57c6a50b98524cbe747678ba355d1be2f0a80be2248f8171560", operations: [
    "33d05999-2106-55c6-b71a-49cb9e939919",
    "1f099d5f-5688-5608-8e2f-475d3b103a11",
    "849dc189-ae78-5985-ae5a-7a5dbbb31a6a",
    "92ebdd3a-8902-5e68-884d-532f42b042b3",
    "152e7202-bc53-5906-82fc-cb2b917adae8",
    "695599b7-98d7-5dd0-a613-b572abcaee4b",
    "b28f14cc-697e-5ebe-9b6a-5a64a0062c42",
    "40c43fee-4ef1-568f-bdb9-fd526d321c33",
    "de24f8f8-97f5-5ff6-af32-8904f75e58a1",
    "0a54b75b-91d2-5a41-952a-871c6ba819a6",
    "82e6fe1d-aeaf-5fa6-a142-33f3ed39564a",
    "0da76ff3-7178-5a78-ad4c-202dd11ed616",
  ] },
];

function coverageOutcome(value: Record<string, unknown>, ordinal: number) {
  const grant = coverageGrants.find(g => ordinal === g.preview || (g.first <= ordinal && ordinal < g.first + 12));
  if (!grant) return false;
  if (ordinal === grant.preview) {
    return keys(value, ["state", "ordinal", "operation", "request_sha256", "parent_sha256"]) &&
      value.state === "prepared" && value.operation === grant.operations[0] &&
      value.request_sha256 === grant.request && value.parent_sha256 === coverageRoot;
  }
  const step = ordinal - grant.first;
  if (value.operation !== grant.operations[step] || !knownFollowupFields(value)) return false;
  if (value.state === "closed") return true;
  if (step === 0 && value.request_sha256 !== grant.request) return false;
  if (value.state !== "settled") return pendingFollowup(value);
  const actual = value.actual_nano_usd;
  const revision = [6, 8, 10].includes(step);
  const cap = step < 3 ? [236_644_000, 247_396_000, 236_644_000][step] : revision ? 255_076_000 : 242_788_000;
  if (!hash(value.request_sha256) || !hash(value.response_sha256) || !hash(value.parsed_sha256) ||
    typeof actual !== "number" || !Number.isSafeInteger(actual) || actual < 0 || actual > cap) return false;
  const next = value.next_ordinal;
  if (value.verdict === "invalid") return next === null;
  if (value.verdict !== "usable") return false;
  if (step === 0) return next === ordinal + 1 || next === ordinal + 3;
  if (step < 5) return next === ordinal + 1;
  if (next === null || (revision && next === ordinal + 1)) return true;
  return [6, 8, 10].some(i => i > step && next === grant.first + i);
}

export function followupOutcome(value: unknown): value is PairedStatus {
  if (!(record(value) && uuid(value.operation))) return false;
  const ordinal = value.ordinal;
  if (typeof ordinal === "number" && Number.isInteger(ordinal) && ordinal >= 261 && ordinal <= 286) {
    return coverageOutcome(value, ordinal);
  }
  if (typeof ordinal === "number" && Number.isInteger(ordinal) && ordinal >= 249 && ordinal <= 260) {
    if (ordinal >= 255) {
      if ((ordinal === 257 || ordinal === 260) && value.request_sha256 !== "ceca048b5133fc7bc66002dc209cc2af71f8544d823e46c1a699a5ecfdd0ac73") return false;
      return repairOutcome(value, ordinal, ordinal >= 258 ? repairGrants.readingRecovery : repairGrants.verifiedReading);
    }
    return repairOutcome(value, ordinal, ordinal < 252 ? repairGrants.savedReading : repairGrants.savedReadingContinuation);
  }
  if (typeof ordinal === "number" && Number.isInteger(ordinal) && ordinal >= 229 && ordinal <= 248) {
    return firstDeliveryOutcome(value, ordinal);
  }
  if (typeof ordinal === "number" && Number.isInteger(ordinal) && ordinal >= 211 && ordinal <= 228) {
    return repairOutcome(value, ordinal, ordinal >= 223 ? repairGrants.editionScope : repairGrants.afterFinal);
  }
  if (typeof ordinal === "number" && Number.isInteger(ordinal) && ordinal >= 195 && ordinal <= 210) {
    return blindOutcome(value, ordinal);
  }
  if (typeof ordinal === "number" && ((ordinal >= 111 && ordinal <= 126) || (ordinal >= 148 && ordinal <= 155) || ordinal === 171 || ordinal === 172 || (ordinal >= 176 && ordinal <= 194))) return scopedFinalOutcome(value, ordinal);
  if (typeof ordinal === "number" && Number.isInteger(ordinal) && ordinal >= 94 && ordinal <= 99) {
    return cohortOutcome(value, ordinal, 94, valleyTrial.operations);
  }
  if (typeof ordinal === "number" && Number.isInteger(ordinal) && ordinal >= 157 && ordinal <= 168) {
    const offset = ordinal < 163 ? 0 : 6;
    return cohortOutcome(value, ordinal, 157 + offset, remainingOperations.slice(offset, offset + 6));
  }
  if (ordinal === 169 || ordinal === 170) {
    return keys(value, ["state", "ordinal", "operation", "request_sha256", "parent_sha256"]) &&
      value.state === "prepared" && value.operation === remainingOperations[(ordinal - 169) * 6] &&
      hash(value.request_sha256) && value.parent_sha256 === remainingEditionManifest;
  }
  if (typeof ordinal === "number" && Number.isInteger(ordinal) && ordinal >= 127 && ordinal <= 144) {
    const offset = Math.floor((ordinal - 127) / 6) * 6;
    return cohortOutcome(value, ordinal, 127 + offset, firstEditionOperations.slice(offset, offset + 6));
  }
  if (typeof ordinal === "number" && [145, 146, 147].includes(ordinal)) {
    return keys(value, ["state", "ordinal", "operation", "request_sha256", "parent_sha256"]) &&
      value.state === "prepared" && value.operation === firstEditionOperations[(ordinal - 145) * 6] &&
      hash(value.request_sha256) && value.parent_sha256 === firstEditionManifest;
  }
  if (value.ordinal === 100) return keys(value, ["state", "ordinal", "operation", "request_sha256", "parent_sha256"]) &&
    value.state === "prepared" && value.operation === valleyTrial.operations[0] && hash(value.request_sha256) &&
    value.parent_sha256 === valleyTrial.manifest;
  if (typeof value.ordinal === "number" && [91, 92, 93].includes(value.ordinal)) {
    return value.state === "prepared" && value.operation === cohortOperations[(value.ordinal - 91) * 6] &&
      hash(value.request_sha256) && value.parent_sha256 === cohortManifest;
  }
  if (value.ordinal === 71) return value.state === "prepared" && value.operation === simplifiedNode.operation &&
    hash(value.request_sha256) && value.parent_sha256 === "c29ebf1b48fb9499273a625982780c4bff17d744a33f174b815f313b3fcd594c";
  if (value.ordinal === 69) return value.state === "prepared" && value.operation === traditionalNode.operation &&
    hash(value.request_sha256) && value.parent_sha256 === "32ac8611b3711fdd95ef7ec7522298ef12f705401bf7b7a6153b37d8ac35427d";
  if (value.ordinal === 67) return value.state === "prepared" && value.operation === repairNodes[0].operation &&
    hash(value.request_sha256) && value.parent_sha256 === "9bebed7de42ea1f536b79b3401776477423aa46a6bcd9af8646556aa76b55add";
  if (value.ordinal === 63) return value.state === "prepared" && value.operation === savedNodes[49].operation &&
    hash(value.request_sha256) && value.parent_sha256 === "d06c5fb7ddf028151801b18d8cfc1ff5ce6178299db2cdf9bf9be5853721941a";
  if (value.ordinal === 0) return value.state === "prepared" && hash(value.request_sha256) && hash(value.parent_sha256);
  return checkPaired(value, true);
}

const savedNodes: ReadonlyArray<{ operation: string; maximum: number; next: number[]; request?: string }> = [
  { operation: "9edd4081-cc23-5a24-b3b0-a71b1458e388", maximum: 255_076_000, next: [12] },
  { operation: "fb474921-0993-5133-9c7a-2d0e653ffb36", maximum: 255_076_000, next: [13] },
  { operation: "9de92f27-67fe-500c-a09e-5712dc7914da", maximum: 236_644_000, next: [14, 16] },
  { operation: "b6879d15-aeb8-5510-a8e1-16650526f8c1", maximum: 247_396_000, next: [15] },
  { operation: "c3ad6825-608e-53f4-9162-0f01b80ec149", maximum: 236_644_000, next: [16] },
  { operation: "7f637483-7521-555a-bd34-9148fdc6e572", maximum: 236_644_000, next: [17] },
  { operation: "69ed0339-d0d9-5e80-b8bd-50d3b9cf1cf6", maximum: 236_644_000, next: [18] },
  { operation: "3f2e7a9b-0f86-5305-abb0-379dc934a3cc", maximum: 236_644_000, next: [] },
  { operation: "6d10aa30-574f-5dab-8aca-c3ee8473f483", maximum: 236_644_000, next: [],
    request: "4e14cb35f9cb6d7e201f698e06a4ab48b603e8f803d4d3f5e9735c181462d6d1" },
  { operation: "ef4b689c-3309-5556-ae97-1344c2bbc19f", maximum: 236_644_000, next: [],
    request: "28d898e8441989bb93fbae1fa659588b1323c3a998dce89ad551f4c16108db20" },
  { operation: "fd32d1c1-4ee1-5709-ba86-3b1b5f821a17", maximum: 236_644_000, next: [],
    request: "7e1d3c2dc71272db906e49bb945ce09817634e556c901e52891eb8bf1f420d46" },
  { operation: "c9a8ca0b-ecbb-544c-8fe2-c85bd8b08552", maximum: 236_644_000, next: [],
    request: "7fae8e74de358e61fb57b90f2c06db9fd0355a97b7ec97fe77425008e2f14e23" },
  { operation: "aea42a76-501b-5b66-929c-6375670ea65f", maximum: 236_644_000, next: [],
    request: "654c6549f38b4d98e9f03adb59843275a1442246c26c346f76685d430fc0973c" },
  { operation: "c3fc0032-c3aa-5778-b9b5-355e6f4453f8", maximum: 242_788_000, next: [25],
    request: "dd9a8178b6505d70d81b8798fa50fc9ded94f9d1645304a90d505f93d3828e69" },
  { operation: "63a414f9-8e70-5755-974b-b950242b8054", maximum: 236_644_000, next: [26] },
  { operation: "e45c294c-0583-53e2-a7df-302e4c151a5f", maximum: 255_076_000, next: [27],
    request: "5c42472efedc9b932f782ae748821a39d90c6768c4af932ec168d0611e2b002f" },
  { operation: "e4c3e526-4239-524e-81f1-de3850c3eb76", maximum: 255_076_000, next: [28],
    request: "6321013426fb68f267d255747490da9cac186e6edee38b27b389ef3f9766018b" },
  { operation: "ed28c27e-08ed-590d-b056-760fc1dfba19", maximum: 236_644_000, next: [29, 31, 32, 33] },
  { operation: "40f1ff7d-41c8-5e0d-9afb-22d19f930be9", maximum: 247_396_000, next: [30] },
  { operation: "60f7220c-3e86-525b-ae76-020e695981d9", maximum: 236_644_000, next: [31, 32, 33] },
  { operation: "2d47e69d-c268-54fa-8017-e642fc74c6ed", maximum: 236_644_000, next: [32, 33] },
  { operation: "fb8f0f19-d44c-5c68-b85c-bda4a764eb00", maximum: 236_644_000, next: [33] },
  { operation: "3293cce3-d174-54b7-aaeb-d612c4074381", maximum: 236_644_000, next: [] },
  { operation: "9a1c65dd-3b3f-5709-bed5-5440c38a264f", maximum: 236_644_000, next: [35], request: "c9ffee479c528ef02a342094790d578312f20e3fe88600589ed6155f972e8afd" },
  { operation: "8194e372-53f1-51a0-b89a-0a23f5dd66f2", maximum: 236_644_000, next: [36] },
  { operation: "6ff40a90-c0f6-51da-8c37-d03e6999badb", maximum: 236_644_000, next: [37] },
  { operation: "a8f63488-eb67-55f2-8268-cfef8f27081e", maximum: 236_644_000, next: [] },
  { operation: "142a1c3b-5c84-53dd-821c-d3cdce5bb406", maximum: 242_788_000, next: [39], request: "7b3272f72544a59141f0f8941cd90a01ddbf76cb3011e2a82ef4f1122665bc22" },
  { operation: "a788f396-5067-5aed-92ce-be44cbb1499d", maximum: 236_644_000, next: [40] },
  { operation: "2cc64968-42af-51a9-8df8-224af98fef42", maximum: 255_076_000, next: [41], request: "d7a9357013530316a4cb698f7be1c7ca39d798f25096c8609cebbf5cef83f9d6" },
  { operation: "fc613eb5-3504-542f-9472-55bca78be378", maximum: 255_076_000, next: [42], request: "fe3eeca3c99e9d5d22999797d5c583e6414ef2781ce3cebb75ed9e96c19142a7" },
  { operation: "320e1c71-ecbc-53db-8af7-6449e52d4b1e", maximum: 255_076_000, next: [43], request: "982bb5116b9aa889c342f7d52a1ed9df420346b8416035623773a91b8bb58d8a" },
  { operation: "1acf7e15-4ad1-5041-9f7a-4b08916a14a2", maximum: 236_644_000, next: [44, 46, 47, 48] },
  { operation: "14f3e997-83b1-54ce-adb4-7f74f7a1af8a", maximum: 247_396_000, next: [45] },
  { operation: "49685bc1-551c-58f7-a2e4-3e7f28284173", maximum: 236_644_000, next: [46, 47, 48] },
  { operation: "8f4923ee-2acd-543d-ac8c-b1bfe611694a", maximum: 236_644_000, next: [47, 48] },
  { operation: "1bfd40cf-4a23-5bb7-bdd3-b88c5dd94563", maximum: 236_644_000, next: [48] },
  { operation: "ee33e53d-5e2d-5f88-9081-4b67a0789bc5", maximum: 236_644_000, next: [] },
  { operation: "5306b3bc-9fe6-5706-948a-2dc578aa22d3", maximum: 242_788_000, next: [50], request: "ffa3a960200d5c76ca5865940dc8d5611d24111e19ad434bcf12c8aa21a5a68a" },
  { operation: "0c017c9c-f8ff-5b09-8b14-35c4216c6dda", maximum: 236_644_000, next: [51] },
  { operation: "62ae1518-e0bd-5ed9-b3a4-e37938531714", maximum: 255_076_000, next: [52], request: "5af05850348bfb442348fdef3284c7a9a07733ffd23ad898154ab8b84e5c999b" },
  { operation: "117b41ed-19b9-5a3e-91bd-9bf5c696bae6", maximum: 255_076_000, next: [53], request: "c57ee96c2439835df2b5a4ba2b0f0eecc83b2f849bdf03f35d5031a6dbf7dae1" },
  { operation: "7442c6ea-c1a3-5332-8f1c-8876278b549c", maximum: 255_076_000, next: [54], request: "900a0c76339e99eb5e660e65f140271bf4df5fb92ef34f4b2546dd8d3447ef85" },
  { operation: "142a1e19-e626-5ff0-b8bc-ad24d9009831", maximum: 236_644_000, next: [55, 57, 58, 59] },
  { operation: "4754f7f2-aad0-5d73-8458-9dd5446e252f", maximum: 247_396_000, next: [56] },
  { operation: "1a9a1f98-4cc5-580a-84b7-8470ce3333a9", maximum: 236_644_000, next: [57, 58, 59] },
  { operation: "918fb616-722d-538a-b796-96f3287b23b3", maximum: 236_644_000, next: [58, 59] },
  { operation: "634e45df-d866-5f5f-90ee-0bf189b522d2", maximum: 236_644_000, next: [59] },
  { operation: "705599d7-f3c6-5409-953a-a6a2838a4624", maximum: 236_644_000, next: [] },
  { operation: "65c119e0-c777-5e17-a75c-49314f40e9a1", maximum: 242_788_000, next: [61] },
  { operation: "a1e9ecf6-20a4-563e-8500-dc0f5be1a6a8", maximum: 242_788_000, next: [62] },
  { operation: "5dca9bf9-2104-5308-a150-b5e30e453f38", maximum: 242_788_000, next: [] },
];

function readerEdition(arms: Record<string, unknown>, review: unknown, lang: string, count = 29) {
  if (!record(review) || Object.keys(arms).length !== 1 || Object.keys(review).length !== 1) return false;
  const rows = arms[lang], locations = review[lang];
  if (!record(rows) || !record(locations) || Object.keys(locations).length !== count) return false;
  const retained = Object.entries(locations).filter(([, v]) => record(v) && v.action === "retain");
  if (retained.length !== Object.keys(rows).length) return false;
  return Object.entries(locations).every(([key, item]) => {
    if (!record(item)) return false;
    if (item.action === "exclude") return !(key in rows) && typeof item.reason === "string" && item.reason.length > 0;
    const target = item.action === "retain" ? key : item.retained;
    if (typeof target !== "string" || typeof item.section !== "string" ||
        (item.action !== "retain" && (item.action !== "duplicate" || key in rows))) return false;
    const row = rows[target];
    return record(row) && row.unit_id === target && row.section === item.section &&
      Array.isArray(row.support) && Array.isArray(row.contrary) && (typeof row.draft === "string" || record(row.draft));
  });
}

const repairNodes: typeof savedNodes = [
  { operation: "f5f8a4d7-abaa-5bcc-9aa9-bb367cf7f5a1", maximum: 242_788_000, next: [65] },
  { operation: "c499dbad-9804-5f05-baed-fc0fce7882f5", maximum: 242_788_000, next: [66] },
  { operation: "aaf4cc4d-4932-58db-b00d-f8a4633b4bac", maximum: 242_788_000, next: [] },
];

const traditionalNode: typeof savedNodes[number] = {
  operation: "9c46a0a3-f7ab-5c4f-8cab-16d68494b9f1", maximum: 242_788_000, next: [],
};

const traditionalRepairNode: typeof savedNodes[number] = {
  operation: "30fcecf9-42b0-5a04-a948-6446c1640542", maximum: 242_788_000, next: [],
  request: "70d115c0ca75bffe6f8264ff21eb8c0f6a256edc294d501d3b7c139f65c0aba4",
};

const simplifiedNode: typeof savedNodes[number] = {
  operation: "b19eba7b-c110-5de5-98a8-88647caf46da", maximum: 242_788_000, next: [],
};

function checkPaired(value: unknown, followup: boolean): value is PairedStatus {
  const limit = followup ? 90 : 22;
  if (!record(value) || !uuid(value.operation) || typeof value.ordinal !== "number" ||
      !Number.isInteger(value.ordinal) || value.ordinal < 1 || value.ordinal > limit) return false;
  if (followup && (value.ordinal === 63 || value.ordinal === 67 || value.ordinal === 69 || value.ordinal === 71)) return false;
  const isCohort = followup && value.ordinal >= 73;
  const step = (value.ordinal - 73) % 6;
  const sample = Math.floor((value.ordinal - 73) / 6);
  const count = [28, 40, 29][sample];
  const saved = isCohort ? {
    operation: cohortOperations[value.ordinal - 73],
    maximum: [236_644_000, 247_396_000, 236_644_000, 242_788_000, 242_788_000, 242_788_000][step],
    next: (step === 0 ? [1, 3] : step < 5 ? [step + 1] : []).map(i => 73 + sample * 6 + i),
    request: undefined,
  } : followup && value.ordinal === 72 ? traditionalRepairNode : followup && value.ordinal === 70 ? simplifiedNode : followup && value.ordinal === 68 ? traditionalNode : followup && value.ordinal >= 64 ? repairNodes[value.ordinal - 64]
    : followup && value.ordinal >= 11 ? savedNodes[value.ordinal - 11] : undefined;
  if (saved && value.operation !== saved.operation) return false;
  const postReview = followup && value.ordinal >= 9 && value.ordinal <= 10;
  if (postReview && value.operation !== (value.ordinal === 9 ? "d5bbefae-ee82-5a70-9b74-64c4aebada78" : "0b6a24ee-b0c9-5420-b8d2-0ffc02f59caf")) return false;
  if (value.state === "closed") return true;
  if (!hash(value.request_sha256) || (saved?.request && saved.request !== value.request_sha256) || (value.ordinal === 9 && postReview &&
    value.request_sha256 !== "06f789dd113f4a04f14135c2cd97ff9ab049175161e38dde49e2a667f929535d")) return false;
  if (value.state !== "settled") return ["reserved", "bound", "already_invoked",
    "unknown_dispatch", "usage_unknown", "unattributed_response"].includes(String(value.state));
  const maximum = saved ? saved.maximum : postReview ? (value.ordinal === 9 ? 247_396_000 : 236_644_000) : 255_076_000;
  if (!hash(value.response_sha256) || !hash(value.parsed_sha256) ||
      !["usable", "revise", "patched", "invalid"].includes(String(value.verdict)) ||
      typeof value.actual_nano_usd !== "number" || !Number.isSafeInteger(value.actual_nano_usd) ||
      value.actual_nano_usd < 0 || value.actual_nano_usd > maximum) return false;
  if (value.next_ordinal !== null) {
    if (saved === traditionalNode || saved === simplifiedNode || saved === traditionalRepairNode) return false;
    if (isCohort && step >= 3) {
      const lang = locales[step - 3], final = value.language_final;
      if (!record(final) || !record(final.decisions) || !record(final.invalid) ||
          !readerEdition({ [lang]: value.published }, { [lang]: final.locations }, lang, count)) return false;
    }
    if (!isCohort && saved && value.ordinal >= 60) {
      const lang = locales[value.ordinal - (value.ordinal >= 64 ? 64 : 60)], final = value.language_final;
      if (!record(final) || !record(final.decisions) || !record(final.locations) || !record(final.invalid) ||
          Object.keys(final.invalid).length || (lang === "en" && Object.keys(final.decisions).length !== 38) ||
          !readerEdition({ [lang]: value.published }, { [lang]: final.locations }, lang, 40)) return false;
    }
    if (saved) return value.verdict === "usable" && typeof value.next_ordinal === "number" &&
      saved.next.includes(value.next_ordinal) && !("editions" in value) && !("partial_editions" in value);
    if (followup && (postReview ? value.ordinal !== 9 || value.next_ordinal !== 10 : Number(value.next_ordinal) > 8)) return false;
    return (postReview ? value.verdict === "usable" : value.verdict !== "invalid") &&
      !("partial_editions" in value) && typeof value.next_ordinal === "number" && Number.isInteger(value.next_ordinal) &&
      value.ordinal < value.next_ordinal && value.next_ordinal <= limit && !("editions" in value);
  }
  const partial = value.verdict === "invalid";
  const arms = partial ? value.partial_editions : value.editions;
  if (partial && ("editions" in value || "review" in value)) return false;
  if (!partial && (!record(value.review) || "partial_editions" in value)) return false;
  if (!record(arms)) return false;
  if (saved && value.ordinal >= 24) {
    if (partial) return !("baseline" in arms) || (record(arms.baseline) &&
      Object.entries(arms.baseline).every(([lang, reading]) => locales.some(l => l === lang) && edition(reading, lang)));
    if (!(isCohort ? [0, 2, 5].includes(step) : [28, 30, 31, 32, 33, 34, 37, 43, 45, 46, 47, 48, 54, 56, 57, 58, 59, 62, 66, 68, 70, 72].includes(value.ordinal)) || value.verdict !== "usable" || !record(value.review) ||
        !record(value.review.first_review) || !record(value.review.first_review.decisions) ||
        !record(value.review.first_review.errors) || !record(value.review.final) ||
        !record(arms.baseline) || !record(arms.candidate)) return false;
    const { baseline, candidate } = arms, finals = value.review.final;
    const keys = [...Object.keys(value.review.first_review.decisions), ...Object.keys(value.review.first_review.errors)];
    if (isCohort && (keys.length !== count || Object.keys(baseline).length !== 3 ||
        Object.keys(candidate).length !== 3 || Object.keys(finals).length !== 3)) return false;
    const claimCount = isCohort ? [23, 35, 23][sample] : value.ordinal >= 49 ? 37 : value.ordinal >= 38 ? 35 : 23;
    if (keys.length < claimCount || keys.length > claimCount + 16 || new Set(keys).size !== keys.length) return false;
    if (value.ordinal === 68 || value.ordinal === 70 || value.ordinal === 72) {
      const language = value.ordinal === 70 ? "zh-CN" : "zh-TW";
      const final = finals[language];
      return keys.length === 40 && Object.keys(baseline).length === 3 &&
        locales.every(lang => edition(baseline[lang], lang)) &&
        Object.keys(candidate).length === 1 && Object.keys(finals).length === 1 &&
        record(final) && record(final.decisions) && Object.keys(final.decisions).length === 38 &&
        Object.keys(final.decisions).every(k => keys.includes(k)) &&
        record(final.invalid) && !Object.keys(final.invalid).length &&
        record(final.locations) && keys.every(k => Object.hasOwn(final.locations as object, k)) &&
        readerEdition(candidate, { [language]: final.locations }, language, 40);
    }
    return locales.every(lang => {
      const final = finals[lang];
      return edition(baseline[lang], lang) && record(final) && record(final.locations) &&
        keys.every(k => k in (final.locations as Record<string, unknown>)) &&
        readerEdition({ [lang]: candidate[lang] }, { [lang]: final.locations }, lang, keys.length);
    });
  }
  if (saved?.request) {
    if (partial) return Object.keys(arms).length === 0;
    return value.verdict === "usable" && readerEdition(arms, value.review, locales[value.ordinal >= 22 ? value.ordinal - 21 : value.ordinal - 19]);
  }
  if (saved) {
    if (partial) return !("baseline" in arms) || (record(arms.baseline) && Object.entries(arms.baseline)
      .every(([language, v]) => locales.some(l => l === language) && edition(v, language)));
    if (![13, 15, 18].includes(value.ordinal) || value.verdict !== "usable" || !record(value.review) ||
        !record(value.review.first_review) || Object.keys(value.review.first_review).length !== 29 ||
        !record(arms.baseline) || !record(arms.candidate)) return false;
    const { baseline, candidate } = arms;
    return locales.every(lang => edition(baseline[lang], lang)) &&
      (value.ordinal === 18 ? locales.every(lang => record(candidate[lang])) : Object.keys(candidate).length === 0);
  }
  if (partial && Object.keys(arms).length === 0) return true;
  if (postReview) {
    return !partial && value.ordinal === 10 && value.verdict === "usable" && Object.keys(arms).length === 0 &&
      checkedRevisions(value.review);
  }
  const noContent = !partial && followup && value.ordinal === 2 &&
    record(value.review) && record(value.review.content_decisions) &&
    Object.keys(value.review.content_decisions).length === 19 &&
    Object.values(value.review.content_decisions).every(v => record(v) && (v.action === "omit" || v.action === "revise"));
  return ["baseline", "candidate"].every(arm => {
    if (arm === "candidate" && noContent) return record(arms.candidate) && !Object.keys(arms.candidate).length;
    const versions = arms[arm];
    return record(versions) && Object.keys(versions).every(key => locales.some(lang => lang === key)) &&
      locales.every(lang => partial && !(lang in versions) || edition(versions[lang], lang));
  });
}
