import assert from "node:assert/strict";
import test from "node:test";
import { createDeadMan } from "../src/deadman.js";

// A gateway that answers after a moment; `failing` lists the commands that fail (once each entry).
function gateway(failing = []) {
  const sent = [];
  const send = async (name) => {
    sent.push(name);
    await new Promise((resolve) => setTimeout(resolve, 5));
    const index = failing.indexOf(name);
    if (index >= 0) {
      failing.splice(index, 1);
      throw new Error(`${name} failed`);
    }
  };
  return { sent, send };
}

test("the release follows its drive command even when the next button is pressed at once", async () => {
  const { sent, send } = gateway();
  const state = {};
  const drive = createDeadMan(send, state);
  drive.press("DRIVEUP");
  drive.release();
  drive.press("DRIVEDOWN");
  await drive.release();
  assert.deepEqual(sent, ["DRIVEUP", "KEYRELEASE", "DRIVEDOWN", "KEYRELEASE"]);
  assert.deepEqual(state, { held: null, pending: 0, moved: true, unsure: false });
});

test("a second button does nothing while one is held", async () => {
  const { sent, send } = gateway();
  const drive = createDeadMan(send, {});
  drive.press("DRIVEUP");
  drive.press("DRIVEDOWN");
  await drive.release();
  await drive.release();
  assert.deepEqual(sent, ["DRIVEUP", "KEYRELEASE"]);
});

test("a release that fails is repeated and then replaced by a stop", async () => {
  const { sent, send } = gateway(["KEYRELEASE", "KEYRELEASE"]);
  const state = {};
  const drive = createDeadMan(send, state);
  drive.press("DRIVEUP");
  await drive.release();
  assert.deepEqual(sent, ["DRIVEUP", "KEYRELEASE", "KEYRELEASE", "DRIVESTOP"]);
  assert.equal(state.unsure, false);
});

test("the user is told when the drive could not be stopped, until a stop gets through", async () => {
  const { send } = gateway(["KEYRELEASE", "KEYRELEASE", "DRIVESTOP"]);
  const state = {};
  const drive = createDeadMan(send, state);
  drive.press("DRIVEUP");
  await assert.rejects(drive.release());
  assert.equal(state.unsure, true);
  await drive.stop();
  assert.equal(state.unsure, false);
});

test("stop waits for the drive command on its way and releases the button first", async () => {
  const { sent, send } = gateway();
  const state = {};
  const drive = createDeadMan(send, state);
  drive.press("DRIVEUP");
  await drive.stop();
  await drive.release(); // the finger comes up afterwards: nothing left to do
  assert.deepEqual(sent, ["DRIVEUP", "KEYRELEASE", "DRIVESTOP"]);
});

test("a position is stored only after the drive was told to stop", async () => {
  const { sent, send } = gateway();
  const state = {};
  const drive = createDeadMan(send, state);
  drive.press("DRIVEDOWN");
  drive.release();
  await drive.store();
  assert.deepEqual(sent, ["DRIVEDOWN", "KEYRELEASE", "STOREPOSITION"]);
  assert.equal(state.moved, false);
});
