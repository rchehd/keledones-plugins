import assert from "node:assert/strict";
import test from "node:test";
import { decisionWorkflow } from "../ui/decision-ui.js";

const view = { handle: "example", task: "task", revision: "revision" };

function host(serverTools, reply) {
  return {
    getHostCapabilities: () => ({ serverTools }),
    callServerTool: async () => reply,
    sendMessage: async () => ({ isError: false }),
  };
}

test("falls back to chat without server tools or a handle", async () => {
  for (const [app, current] of [[host(undefined), view], [host({}), { ...view, handle: undefined }]]) {
    const workflow = decisionWorkflow(app, current, "submit", "decision");
    assert.equal(workflow.viaChat, true);
    assert.deepEqual(await workflow.save({ action: "approve" }), { status: "CHAT_REQUIRED" });
  }
});

test("preserves validation errors and saves through supported tools", async () => {
  const success = decisionWorkflow(host({}, { structuredContent: { status: "PASS" } }), view, "submit", "decision");
  assert.equal(success.viaChat, false);
  assert.deepEqual(await success.save({}), { status: "PASS" });
  const error = decisionWorkflow(host({}, { isError: true, structuredContent: { status: "CHAT_REQUIRED" } }), view, "submit", "decision");
  assert.equal(await error.save({}), null);
  const expired = decisionWorkflow(host({}, { structuredContent: { status: "CHAT_REQUIRED" } }), view, "submit", "decision");
  assert.deepEqual(await expired.save({}), { status: "CHAT_REQUIRED" });
});

test("local reports remain read-only", () => {
  assert.equal(decisionWorkflow(null, view, "submit", "decision").save, false);
});
