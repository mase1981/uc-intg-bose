"""Bose audio setting numbers (bass, treble, ...) for devices that expose them."""

import logging
from typing import Any

from ucapi import StatusCodes, number
from ucapi_framework import NumberEntity

from uc_intg_bose.config import BoseConfig
from uc_intg_bose.const import AUDIO_SETTINGS
from uc_intg_bose.device import BoseDevice

_LOG = logging.getLogger(__name__)


class BoseAudioNumber(NumberEntity):
    def __init__(
        self, device_config: BoseConfig, device: BoseDevice, option: str, limits: dict[str, int]
    ) -> None:
        self._device = device
        self._option = option
        self._min = limits["min"]
        self._max = limits["max"]
        self._step = limits["step"]
        super().__init__(
            f"number.{device_config.identifier}.{option.lower()}",
            f"{device_config.name} {AUDIO_SETTINGS[option]}",
            [],
            {number.Attributes.STATE: number.States.UNKNOWN, number.Attributes.VALUE: None},
            options={
                number.Options.MIN: self._min,
                number.Options.MAX: self._max,
                number.Options.STEP: self._step,
                number.Options.DISPLAY_MODE: number.DisplayMode.SLIDER,
            },
            cmd_handler=self._handle_command,
        )
        self.subscribe_to_device(device)

    async def sync_state(self) -> None:
        if not self._device.available:
            self.update({number.Attributes.STATE: number.States.UNAVAILABLE})
            return
        self.update({
            number.Attributes.STATE: number.States.ON,
            number.Attributes.VALUE: self._device.audio_value(self._option),
        })

    async def _handle_command(
        self, entity: Any, cmd_id: str, params: dict | None = None, *_a: Any
    ) -> StatusCodes:
        params = params or {}
        current = self._device.audio_value(self._option)
        current = self._min if current is None else current
        step = params.get("step") or self._step
        try:
            if cmd_id == number.Commands.SET_VALUE and "value" in params:
                target = float(params["value"])
            elif cmd_id == number.Commands.INCREMENT:
                target = current + float(step)
            elif cmd_id == number.Commands.DECREMENT:
                target = current - float(step)
            else:
                return StatusCodes.NOT_IMPLEMENTED
        except (TypeError, ValueError):
            return StatusCodes.BAD_REQUEST
        target = int(round(max(self._min, min(self._max, target))))
        try:
            await self._device.set_audio_setting(self._option, target)
        except Exception as err:  # pylint: disable=broad-exception-caught
            _LOG.error("[%s] Audio setting error: %s", entity.id, err)
            return StatusCodes.SERVER_ERROR
        return StatusCodes.OK


def create_numbers(device_config: BoseConfig, device: BoseDevice) -> list[BoseAudioNumber]:
    return [
        BoseAudioNumber(device_config, device, option, limits)
        for option, limits in (device_config.audio_settings or {}).items()
        if option in AUDIO_SETTINGS
    ]
