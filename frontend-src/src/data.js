// Reads the gateway's tables through the integration and gives the pages
// plain objects with the protocol's numbers already named.
import { batch, call } from "./api";
import { DEVICE_FLAGS, cleanName, deviceType, firstFailure, gatewayState, maskToIds, nameOf } from "./selve";

const result = (answer) => (answer && answer.ok ? answer.result : null);

/** [{service, data}] for every id and each of the given services. */
const perId = (ids, ...services) =>
  ids.flatMap((id) => services.map((service) => ({ service, data: { id } })));

export function toDevice(id, info, values) {
  return {
    id,
    name: cleanName(info && info.name),
    address: info ? info.rfAddress : null,
    typeId: info ? info.deviceType : 0,
    type: deviceType(info ? info.deviceType : 0),
    state: nameOf("deviceState", info ? info.state : 0),
    missing: !info,
    movement: nameOf("movement", values ? values.movementState : 0),
    value: values ? values.value : null, // 0 = top / off ... 100 = bottom / on
    target: values ? values.targetValue : null,
    flags: values ? DEVICE_FLAGS.filter((flag) => values[flag]) : [],
    automatic: values ? Boolean(values.automaticMode) : null,
    dayMode: nameOf("dayMode", values ? values.dayMode : 0),
  };
}

export async function loadDevice(id) {
  const [info, values] = await batch(perId([id], "device_get_info", "device_get_values"));
  return toDevice(id, result(info), result(values));
}

export async function loadDevices() {
  const ids = (await call("device_get_ids")).state || [];
  const rows = await batch(perId(ids, "device_get_info", "device_get_values"));
  return ids.map((id, i) => toDevice(id, result(rows[2 * i]), result(rows[2 * i + 1])));
}

export async function loadIveo() {
  const ids = (await call("iveo_get_ids")).ids || [];
  const rows = await batch(perId(ids, "iveo_get_type"));
  return ids.map((id, i) => {
    const row = result(rows[i]);
    return {
      id,
      name: cleanName(row && row.name),
      active: row ? Boolean(row.activity) : false,
      typeId: row ? row.device_type : 0,
      type: deviceType(row ? row.device_type : 0),
      missing: !row,
    };
  });
}

export async function loadGroups() {
  const ids = (await call("group_get_ids")).ids || [];
  const rows = await batch(perId(ids, "group_read"));
  return ids.map((id, i) => {
    const row = result(rows[i]);
    return {
      id,
      name: cleanName(row && row.name),
      // Integration 3.4.2 decodes the mask itself.
      ids: row ? row.ids || maskToIds(row.mask) : [],
      missing: !row,
    };
  });
}

export async function loadSensors() {
  const ids = (await call("sensor_get_ids")).ids || [];
  const rows = await batch(perId(ids, "sensor_get_info", "sensor_get_values"));
  return ids.map((id, i) => {
    const info = result(rows[2 * i]);
    const values = result(rows[2 * i + 1]);
    return {
      id,
      name: cleanName(info && info.name),
      address: info ? info.rf_address : null,
      values: values || {},
      state: nameOf("sensorState", values ? values.sensor_state : 0),
      missing: !info,
    };
  });
}

export async function loadSenders() {
  const ids = (await call("sender_get_ids")).ids || [];
  const rows = await batch(perId(ids, "sender_get_info", "sender_get_values"));
  return ids.map((id, i) => {
    const info = result(rows[2 * i]);
    const values = result(rows[2 * i + 1]);
    return {
      id,
      name: cleanName(info && info.name),
      address: info ? info.rf_address : null,
      channel: info ? info.rf_channel : null,
      resetCount: info ? info.rf_reset_count : null,
      lastEvent: nameOf("senderEvent", values ? values.last_event : 0),
      missing: !info,
    };
  });
}

export async function loadSenSims() {
  const ids = (await call("sensim_get_ids")).ids || [];
  const rows = await batch(perId(ids, "sensim_get_config", "sensim_get_values", "sensim_get_test"));
  return ids.map((id, i) => {
    const config = result(rows[3 * i]);
    const test = result(rows[3 * i + 2]);
    return {
      id,
      name: cleanName(config && config.name),
      active: config ? Boolean(config.activity) : false,
      values: result(rows[3 * i + 1]) || {},
      testMode: test ? Boolean(test.test_mode) : false,
      missing: !config,
    };
  });
}

const GATEWAY_READS = ["gateway_state", "get_gateway_firmware_version", "get_gateway_serial",
  "get_gateway_spec", "get_led", "get_forward", "get_events", "get_duty", "get_rf", "iveo_get_repeater"];

/** Every gateway setting; a value is null when its read failed (see `failed`). */
export async function loadGateway() {
  const rows = await batch(GATEWAY_READS.map((service) => ({ service })));
  const [state, firmware, serial, spec, led, forward, events, duty, rf, repeater] = rows.map(result);
  return {
    state: state ? gatewayState(state.state) : null,
    firmware: firmware ? firmware.version : null,
    serial: serial ? serial.state : null,
    spec: spec ? spec.state : null,
    led: led ? Boolean(led.state) : null,
    forward: forward ? Boolean(forward.forwarding) : null,
    events,
    // Mode 1 blocks sending at 100 % (3.5); below that it is only the setting.
    duty: duty ? { mode: Number(duty.dutyMode), traffic: duty.rfTraffic, blocked: Number(duty.dutyMode) === 1 && duty.rfTraffic >= 100 } : null,
    rf,
    repeater: repeater ? repeater.repeater_state : null,
    failed: GATEWAY_READS.filter((_, i) => !rows[i] || !rows[i].ok),
    reason: firstFailure(rows),
  };
}
