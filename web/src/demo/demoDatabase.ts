// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

/**
 * Bundled synthetic demo data — mirrors examples/dbc/canforge_demo_dbc.json,
 * examples/ecus/demo_vehicle.json and the diagnostics demo data from the
 * shared contract. Everything here is original synthetic educational data:
 * DTC codes start with "CF", VINs start with "CFSIM".
 */

import type {
  Bus,
  Dtc,
  Ecu,
  MessageDefinition,
  PeriodicMessage,
} from '@/types/canforge'

export const DEMO_NAMESPACE = 'CANForgeDemoVehicle'

export const DEMO_BUS: Bus = {
  name: 'sim_bus_1',
  bitrate: 500000,
  ecu_count: 4,
  frame_count: 0,
  status: 'idle',
}

/** Payload pattern identifiers (identical semantics to the engine + backend). */
export type DemoPattern = 'counter' | 'rpm_sweep' | 'toggle' | 'speed_profile'

export interface DemoEcuDefinition {
  name: string
  bus: string
  baseCanId: number
  periodic: PeriodicMessage[]
}

export const DEMO_ECU_DEFINITIONS: readonly DemoEcuDefinition[] = [
  {
    name: 'EngineECU',
    bus: 'sim_bus_1',
    baseCanId: 0x100,
    periodic: [
      { can_id: 0x100, dlc: 8, period_ms: 10, pattern: 'rpm_sweep' },
    ],
  },
  {
    name: 'TransmissionECU',
    bus: 'sim_bus_1',
    baseCanId: 0x200,
    periodic: [
      { can_id: 0x200, dlc: 8, period_ms: 50, pattern: 'counter' },
    ],
  },
  {
    name: 'BodyECU',
    bus: 'sim_bus_1',
    baseCanId: 0x300,
    periodic: [
      { can_id: 0x300, dlc: 8, period_ms: 200, pattern: 'toggle' },
    ],
  },
  {
    name: 'InstrumentClusterECU',
    bus: 'sim_bus_1',
    baseCanId: 0x400,
    periodic: [
      { can_id: 0x400, dlc: 8, period_ms: 100, pattern: 'speed_profile' },
    ],
  },
]

/** Signal database (identical to the bundled demo DBC asset). */
export const DEMO_MESSAGES: readonly MessageDefinition[] = [
  {
    can_id: 0x100,
    name: 'EngineStatus',
    length: 8,
    signals: [
      {
        name: 'EngineRPM',
        start_bit: 0,
        bit_length: 16,
        byte_order: 'intel',
        is_signed: false,
        scale: 0.25,
        offset: 0.0,
        minimum: 0.0,
        maximum: 8000.0,
        unit: 'rpm',
      },
      {
        name: 'CoolantTempC',
        start_bit: 16,
        bit_length: 8,
        byte_order: 'intel',
        is_signed: true,
        scale: 1.0,
        offset: -40.0,
        minimum: -40.0,
        maximum: 150.0,
        unit: 'degC',
      },
      {
        name: 'ThrottlePositionPct',
        start_bit: 24,
        bit_length: 8,
        byte_order: 'intel',
        is_signed: false,
        scale: 0.4,
        offset: 0.0,
        minimum: 0.0,
        maximum: 100.0,
        unit: '%',
      },
    ],
  },
  {
    can_id: 0x200,
    name: 'TransmissionStatus',
    length: 8,
    signals: [
      {
        name: 'GearPosition',
        start_bit: 0,
        bit_length: 8,
        byte_order: 'intel',
        is_signed: false,
        scale: 1.0,
        offset: 0.0,
        minimum: 0.0,
        maximum: 8.0,
        unit: 'gear',
      },
      {
        name: 'OutputTorque',
        start_bit: 8,
        bit_length: 16,
        byte_order: 'intel',
        is_signed: true,
        scale: 1.0,
        offset: 0.0,
        minimum: -500.0,
        maximum: 2000.0,
        unit: 'Nm',
      },
      {
        name: 'ClutchLocked',
        start_bit: 24,
        bit_length: 1,
        byte_order: 'intel',
        is_signed: false,
        scale: 1.0,
        offset: 0.0,
        minimum: 0.0,
        maximum: 1.0,
        unit: '',
      },
    ],
  },
  {
    can_id: 0x300,
    name: 'BodyStatus',
    length: 8,
    signals: [
      {
        name: 'DoorFrontLeftOpen',
        start_bit: 0,
        bit_length: 1,
        byte_order: 'intel',
        is_signed: false,
        scale: 1.0,
        offset: 0.0,
        minimum: 0.0,
        maximum: 1.0,
        unit: '',
      },
      {
        name: 'DoorFrontRightOpen',
        start_bit: 1,
        bit_length: 1,
        byte_order: 'intel',
        is_signed: false,
        scale: 1.0,
        offset: 0.0,
        minimum: 0.0,
        maximum: 1.0,
        unit: '',
      },
      {
        name: 'HeadlightsOn',
        start_bit: 8,
        bit_length: 1,
        byte_order: 'intel',
        is_signed: false,
        scale: 1.0,
        offset: 0.0,
        minimum: 0.0,
        maximum: 1.0,
        unit: '',
      },
      {
        name: 'BatteryVoltage',
        start_bit: 16,
        bit_length: 8,
        byte_order: 'intel',
        is_signed: false,
        scale: 0.1,
        offset: 0.0,
        minimum: 9.0,
        maximum: 16.0,
        unit: 'V',
      },
    ],
  },
  {
    can_id: 0x400,
    name: 'InstrumentCluster',
    length: 8,
    signals: [
      {
        name: 'VehicleSpeed',
        start_bit: 0,
        bit_length: 16,
        byte_order: 'intel',
        is_signed: false,
        scale: 0.01,
        offset: 0.0,
        minimum: 0.0,
        maximum: 300.0,
        unit: 'km/h',
      },
      {
        name: 'OdometerKm',
        start_bit: 16,
        bit_length: 32,
        byte_order: 'intel',
        is_signed: false,
        scale: 0.1,
        offset: 0.0,
        minimum: 0.0,
        maximum: 2000000.0,
        unit: 'km',
      },
      {
        name: 'FuelLevelPct',
        start_bit: 48,
        bit_length: 8,
        byte_order: 'intel',
        is_signed: false,
        scale: 0.5,
        offset: 0.0,
        minimum: 0.0,
        maximum: 100.0,
        unit: '%',
      },
    ],
  },
]

/** Static ECU list in the GET /api/v1/ecus response shape. */
export function demoEcus(txCounts: ReadonlyMap<string, number>): Ecu[] {
  return DEMO_ECU_DEFINITIONS.map((definition) => ({
    name: definition.name,
    bus: definition.bus,
    base_can_id: `0x${definition.baseCanId.toString(16).toUpperCase()}`,
    tx_count: txCounts.get(definition.name) ?? 0,
    rx_count: 0,
    status: 'online',
    periodic_messages: definition.periodic.map((message) => ({ ...message })),
  }))
}

/* ------------------------------------------------------ diagnostics ------ */

export interface DemoIdentifyInfo {
  part_number: string
  serial_number: string
  synthetic_vin: string
}

const SEGMENTS: Readonly<Record<string, string>> = {
  EngineECU: 'ENG',
  TransmissionECU: 'TRN',
  BodyECU: 'BDY',
  InstrumentClusterECU: 'ICL',
}

export function demoIdentifyInfo(ecuName: string): DemoIdentifyInfo {
  const segment = SEGMENTS[ecuName] ?? 'GEN'
  const index = DEMO_ECU_DEFINITIONS.findIndex(
    (definition) => definition.name === ecuName,
  )
  const number = index >= 0 ? index + 1 : 9
  return {
    part_number: `CFG-${segment}-01`,
    serial_number: `CF-SIM-000${number}`,
    synthetic_vin: `CFSIM2026${segment}000${number}`,
  }
}

/** Initial DTC state per ECU (from the contract's diagnostics demo data). */
export function demoInitialDtcs(ecuName: string): Dtc[] {
  const dtcs: Readonly<Record<string, readonly Dtc[]>> = {
    EngineECU: [
      {
        code: 'CF101',
        status: 'active',
        description: 'Simulated: coolant temperature above threshold',
      },
      {
        code: 'CF102',
        status: 'passive',
        description: 'Simulated: engine oil pressure below threshold',
      },
    ],
    TransmissionECU: [
      {
        code: 'CF201',
        status: 'active',
        description: 'Simulated: unexpected gear ratio slip',
      },
    ],
    BodyECU: [
      {
        code: 'CF301',
        status: 'active',
        description: 'Simulated: driver door ajar signal stuck',
      },
      {
        code: 'CF302',
        status: 'passive',
        description: 'Simulated: battery voltage out of range',
      },
    ],
    InstrumentClusterECU: [
      {
        code: 'CF401',
        status: 'passive',
        description: 'Simulated: instrument cluster backlight flicker',
      },
    ],
  }
  return (dtcs[ecuName] ?? []).map((dtc) => ({ ...dtc }))
}

export interface DemoDidInfo {
  did: string
  label: string
  /** Only valid for a specific ECU (dynamic DIDs). */
  ecu?: string
}

/** Supported DIDs (static + dynamic) for the read_data service. */
export const DEMO_DIDS: readonly DemoDidInfo[] = [
  { did: '0xF190', label: 'Synthetic VIN' },
  { did: '0xF195', label: 'Part number' },
  { did: '0xF197', label: 'Serial number' },
  { did: '0x2101', label: 'EngineRPM (live)', ecu: 'EngineECU' },
  { did: '0x2102', label: 'VehicleSpeed (live)', ecu: 'InstrumentClusterECU' },
]
