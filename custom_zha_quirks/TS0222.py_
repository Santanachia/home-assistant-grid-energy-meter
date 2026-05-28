const fz = require('zigbee-herdsman-converters/converters/fromZigbee');
const tz = require('zigbee-herdsman-converters/converters/toZigbee');
const exposes = require('zigbee-herdsman-converters/lib/exposes');
const reporting = require('zigbee-herdsman-converters/lib/reporting');
const modernExtend = require('zigbee-herdsman-converters/lib/modernExtend');
const legacy = require('zigbee-herdsman-converters/lib/legacy')
const e = exposes.presets;
const ea = exposes.access;
const tuya = require('zigbee-herdsman-converters/lib/tuya');

const definition = {
    // Since a lot of Tuya devices use the same modelID, but use different datapoints
    // it's necessary to provide a fingerprint instead of a zigbeeModel
    fingerprint: [
        {modelID: 'TS0222', manufacturerName: '_TYZB01_4mdqxxnn'},
        {modelID: 'TS0222', manufacturerName: '_TYZB01_m6ec2pgj'},
        {
            // The model ID from: Device with modelID 'TS0601' is not supported
            // You may need to add \u0000 at the end of the name in some cases
            modelID: 'TS0222',
            // The manufacturer name from: Device with modelID 'TS0601' is not supported.
            manufacturerName: '_TZ3000_8uxxzz4b',
        },
    ],
    model: 'TS0222',
    vendor: 'Tuya',
    description: 'Light intensity sensor',
    fromZigbee: [fz.battery, fz.illuminance, legacy.fromZigbee.TS0222],
    toZigbee: [],
    exposes: [e.battery(), e.illuminance(), e.illuminance_lux()],
    configure: tuya.configureMagicPacket,
    meta: {
        // All datapoints go in here
        tuyaDatapoints: [
            [2, 'illuminance_lux', tuya.valueConverter.raw], // <- mapped the datapoint
            [4, 'battery', tuya.valueConverter.raw],             
        ],
    },
    extend: [
        // A preferred new way of extending functionality.
    ],
};

module.exports = definition;