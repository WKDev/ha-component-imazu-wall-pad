"""Constants for the Imazu Wall Pad integration."""

from homeassistant.const import Platform

DOMAIN = "imazu_wall_pad"
BRAND_NAME = "imazu"
MANUFACTURER = "Hyundai HT"
MODEL = "WP-IMAZU"
SW_VERSION = "1.0"

DEFAULT_PORT = 8899

# Connection type constants
CONF_CONNECTION_TYPE = "connection_type"
CONF_DEVICE = "device"
CONNECTION_TCP = "tcp"
CONNECTION_SERIAL = "serial"
DEFAULT_DEVICE = "/dev/ttyUSB0"
DEFAULT_BAUDRATE = 9600

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.LIGHT,
    Platform.SWITCH,
    Platform.FAN,
    Platform.CLIMATE,
    Platform.SENSOR,
    # EV 호출 버튼. ESP32 MITM 프록시 뒤에서만 동작(버스 충돌 없이 forward).
    # MITM 없는 EW11 직결 환경에서는 폴링 충돌로 호출이 실패할 수 있음.
    Platform.BUTTON,
]
PACKET = "packet"

# EV(0x34) 모듈 STATUS의 STATE 바이트. 0x06 = 호출활성(현관 LED ON).
EV_STATE_CALLING = 0x06
# 실제 호출 사이클은 ~40초. 이보다 훨씬 오래 06이 유지되면 모듈 호출 래치가
# 고착된 것으로 보고 "EV 호출 고착" 센서를 켠다(현관 리셋 버튼 필요 신호).
EV_STUCK_THRESHOLD_SECONDS = 180

ATTR_DEVICE = "device"
ATTR_ROOM_ID = "room_id"
ATTR_SUB_ID = "sub_id"
