"""Tuya garage opener quirk exposed as native cover (impulse control)."""

from zigpy.profiles import zgp, zha
from zigpy.quirks import CustomDevice
import zigpy.types as t
from zigpy.zcl import foundation
from zigpy.zcl.clusters.closures import WindowCovering
from zigpy.zcl.clusters.general import Basic, GreenPowerProxy, Groups, Ota, Scenes, Time
from zigpy.zcl.clusters.security import IasZone

from zhaquirks.const import (
    DEVICE_TYPE,
    ENDPOINTS,
    INPUT_CLUSTERS,
    MODELS_INFO,
    OUTPUT_CLUSTERS,
    PROFILE_ID,
)
from zhaquirks.tuya import TUYA_MCU_COMMAND
from zhaquirks.tuya import TuyaLocalCluster
from zhaquirks.tuya.mcu import (
    DPToAttributeMapping,
    TuyaClusterData,
    TuyaMCUCluster,
    TuyaWindowCovering,
)

TUYA_MANUFACTURER_GARAGE = "tuya_manufacturer_garage"


class TuyaGarageImpulseCover(TuyaWindowCovering):
    """Tuya cover cluster that sends the same impulse for open/close/stop."""

    async def command(
        self,
        command_id: foundation.GeneralCommand | int | t.uint8_t,
        *args,
        manufacturer: int | t.uint16_t | None = None,
        expect_reply: bool = True,
        tsn: int | t.uint8_t | None = None,
        **kwargs,
    ):
        """Map cover commands to the module's single impulse button DP."""
        if command_id in (
            WindowCovering.ServerCommandDefs.up_open.id,
            WindowCovering.ServerCommandDefs.down_close.id,
            WindowCovering.ServerCommandDefs.stop.id,
        ):
            cluster_data = TuyaClusterData(
                endpoint_id=self.endpoint.endpoint_id,
                cluster_name=TUYA_MANUFACTURER_GARAGE,
                cluster_attr="button",
                attr_value=True,
                expect_reply=expect_reply,
                manufacturer=manufacturer,
            )
            self.endpoint.device.command_bus.listener_event(TUYA_MCU_COMMAND, cluster_data)
            return foundation.GENERAL_COMMANDS[
                foundation.GeneralCommand.Default_Response
            ].schema(command_id=command_id, status=foundation.Status.SUCCESS)

        return await super().command(
            command_id,
            *args,
            manufacturer=manufacturer,
            expect_reply=expect_reply,
            tsn=tsn,
            **kwargs,
        )


class TuyaGarageIasContact(IasZone, TuyaLocalCluster):
    """Local IAS contact cluster for garage door state."""

    _CONSTANT_ATTRIBUTES = {
        IasZone.AttributeDefs.zone_type.id: IasZone.ZoneType.Contact_Switch
    }


class TuyaGarageManufCluster(TuyaMCUCluster):
    """Tuya garage door opener manufacturer cluster."""

    ep_attribute = TUYA_MANUFACTURER_GARAGE

    class AttributeDefs(TuyaMCUCluster.AttributeDefs):
        """Attribute definitions."""

        button = foundation.ZCLAttributeDef(
            id=0xEF01, type=t.Bool, is_manufacturer_specific=True
        )
        dp_2 = foundation.ZCLAttributeDef(
            id=0xEF02, type=t.uint32_t, is_manufacturer_specific=True
        )
        contact_sensor = foundation.ZCLAttributeDef(
            id=0xEF03, type=t.Bool, is_manufacturer_specific=True
        )
        dp_4 = foundation.ZCLAttributeDef(
            id=0xEF04, type=t.uint32_t, is_manufacturer_specific=True
        )
        dp_5 = foundation.ZCLAttributeDef(
            id=0xEF05, type=t.uint32_t, is_manufacturer_specific=True
        )
        dp_11 = foundation.ZCLAttributeDef(
            id=0xEF0B, type=t.Bool, is_manufacturer_specific=True
        )
        dp_12 = foundation.ZCLAttributeDef(
            id=0xEF0C, type=t.enum8, is_manufacturer_specific=True
        )

    dp_to_attribute: dict[int, DPToAttributeMapping | list[DPToAttributeMapping]] = {
        1: DPToAttributeMapping(TUYA_MANUFACTURER_GARAGE, "button"),
        2: DPToAttributeMapping(TUYA_MANUFACTURER_GARAGE, "dp_2"),
        3: [
            DPToAttributeMapping(
                TuyaGarageImpulseCover.ep_attribute,
                WindowCovering.AttributeDefs.current_position_lift_percentage.name,
                converter=lambda x: 0 if x else 100,
            ),
            DPToAttributeMapping(
                TuyaGarageIasContact.ep_attribute,
                IasZone.AttributeDefs.zone_status.name,
                converter=lambda x: IasZone.ZoneStatus.Alarm_1 if x else 0,
                endpoint_id=2,
            ),
        ],
        4: DPToAttributeMapping(TUYA_MANUFACTURER_GARAGE, "dp_4"),
        5: DPToAttributeMapping(TUYA_MANUFACTURER_GARAGE, "dp_5"),
        11: DPToAttributeMapping(TUYA_MANUFACTURER_GARAGE, "dp_11"),
        12: DPToAttributeMapping(TUYA_MANUFACTURER_GARAGE, "dp_12"),
    }

    data_point_handlers = {
        1: "_dp_2_attr_update",
        2: "_dp_2_attr_update",
        3: "_dp_2_attr_update",
        4: "_dp_2_attr_update",
        5: "_dp_2_attr_update",
        11: "_dp_2_attr_update",
        12: "_dp_2_attr_update",
    }


class TuyaGarageCoverTO(CustomDevice):
    """Tuya garage opener exposed as cover entity."""

    signature = {
        MODELS_INFO: [
            ("_TZE200_nklqjk62", "TS0601"),
            ("_TZE200_wfxuhoea", "TS0601"),
            ("_TZE204_nklqjk62", "TS0601"),
        ],
        ENDPOINTS: {
            1: {
                PROFILE_ID: zha.PROFILE_ID,
                DEVICE_TYPE: zha.DeviceType.SMART_PLUG,
                INPUT_CLUSTERS: [
                    Basic.cluster_id,
                    Groups.cluster_id,
                    Scenes.cluster_id,
                    TuyaGarageManufCluster.cluster_id,
                ],
                OUTPUT_CLUSTERS: [Time.cluster_id, Ota.cluster_id],
            },
            242: {
                PROFILE_ID: zgp.PROFILE_ID,
                DEVICE_TYPE: zgp.DeviceType.PROXY_BASIC,
                INPUT_CLUSTERS: [],
                OUTPUT_CLUSTERS: [GreenPowerProxy.cluster_id],
            },
        },
    }

    replacement = {
        ENDPOINTS: {
            1: {
                PROFILE_ID: zha.PROFILE_ID,
                DEVICE_TYPE: zha.DeviceType.WINDOW_COVERING_DEVICE,
                INPUT_CLUSTERS: [
                    Basic.cluster_id,
                    Groups.cluster_id,
                    Scenes.cluster_id,
                    TuyaGarageManufCluster,
                    TuyaGarageImpulseCover,
                ],
                OUTPUT_CLUSTERS: [Time.cluster_id, Ota.cluster_id],
            },
            2: {
                PROFILE_ID: zha.PROFILE_ID,
                DEVICE_TYPE: zha.DeviceType.IAS_ZONE,
                INPUT_CLUSTERS: [TuyaGarageIasContact],
                OUTPUT_CLUSTERS: [],
            },
            242: {
                PROFILE_ID: zgp.PROFILE_ID,
                DEVICE_TYPE: zgp.DeviceType.PROXY_BASIC,
                INPUT_CLUSTERS: [],
                OUTPUT_CLUSTERS: [GreenPowerProxy.cluster_id],
            },
        },
    }
