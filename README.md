# 현대 HT: Imazu Wall Pad (Home Assistant 통합)

[![HACS][hacs-shield]][hacs-url]
[![Version][version-shield]](#)

현대 HT(Imazu) 월패드를 RS485로 Home Assistant에 연결하는 커스텀 통합구성요소입니다.
EW11(WiFi-RS485 브리지) 또는 USB-RS485 어댑터로 붙습니다.

> 이 레포는 [stkang/ha-component-imazu-wall-pad](https://github.com/stkang/ha-component-imazu-wall-pad)의 포크입니다.
> 원작자의 통합 위에 **콘센트 전력 센서**, **엘리베이터 호출 버튼**, **Serial 직결 연결**, **ESP32 MITM 프록시 지원**을 더했습니다. (자세한 크레딧은 아래 참조.)

<img src="https://github.com/WKDev/ha-component-imazu-wall-pad/blob/master/images/showcase.png?raw=true" title="Showcase" alt="Showcase" />

## 기능

| 도메인 | 엔티티 | 동작 |
|---|---|---|
| 전등 | Light | On/Off |
| 콘센트 | Switch | On/Off |
| 콘센트 전력 | Sensor (W) | 콘센트별 실시간 소비전력 |
| 환풍기 | Fan | On/Off/Manual (Speed 1·2·3) |
| 보일러 | Climate | Off/Heat |
| 가스 밸브 | Switch·Sensor | 잠금만 (안전상 열기 불가) |
| 외출 모드 | Sensor | 상태 표시 |
| 엘리베이터 | Button | 호출 (※ MITM 환경 권장 — 아래 참조) |

## 준비물

- 다음 중 하나로 월패드 RS485에 연결
  - **EW11** (RS485 → WiFi/TCP 브리지)
  - **USB-RS485** 어댑터 (HA 호스트에 직결, Serial)
- Home Assistant `최신버전`
- (선택) RS485 버스 충돌을 제거하고 EV 호출을 안정화하려면 → [ESP32 MITM 프록시](#고급-esp32-mitm-프록시)

## 설치

### HACS

1. HACS → Integrations → 우측 상단 메뉴 → `Custom repositories`
2. `https://github.com/WKDev/ha-component-imazu-wall-pad` 입력, Category는 `Integration` 선택 후 `ADD`
3. HACS → Integrations 에서 `Imazu Wall Pad` 검색 후 설치
4. Home Assistant 재시작

### 수동 설치

1. 이 레포에서 `Code → Download ZIP` 으로 내려받아 `custom_components/imazu_wall_pad` 폴더 확인
2. HA 설정 폴더(`configuration.yaml`이 있는 곳)의 `custom_components/` 아래에 `imazu_wall_pad` 폴더 복사
3. Home Assistant 재시작

## 연결 설정

Home Assistant → 설정 → 기기 및 서비스 → 통합구성요소 추가 → `Imazu` 검색 후, 연결 방식을 고릅니다.

<img src="https://github.com/WKDev/ha-component-imazu-wall-pad/blob/master/images/config_flow.png?raw=true" title="ConfigFlow" alt="ConfigFlow" />

### TCP (EW11)

`Host`(EW11 IP)와 `Port`(기본 8899)를 입력합니다.

EW11 시리얼/통신 설정은 다음과 같이 맞춥니다.

```
Serial Port Settings
  Baud Rate: 9600 / Data Bit: 8 / Stop Bit: 1 / Parity: None
  Buffer: 512 / Gap Time: 50
  Flow Control: Half Duplex
  Cli: Serial String / Serial String: +++ / Waiting Time: 300
  Protocol: None

Communication Settings
  Name: netp / Protocol: Tcp Server
  Local Port: 8899 / Buffer: 512 / Keep Alive: 60 / Timeout: 0
  Max Accept: 3 / Flow Control: Half Duplex
  Security: Disable / Route: Uart
```

### Serial (USB-RS485)

HA 호스트에 USB-RS485 어댑터를 꽂았을 때 사용합니다. `Device` 경로(기본 `/dev/ttyUSB0`)를 입력합니다. Baud는 9600 고정입니다.

## 고급: ESP32 MITM 프록시

월패드는 RS485 버스를 쉼 없이 폴링하므로, HA가 제2의 마스터로 끼면 **버스 충돌**이 생겨 명령이 간헐적으로 실패합니다. 그렇다고 월패드를 버스에서 빼면 엘리베이터 호출이 불가능해집니다(현관 EV 모듈이 월패드 폴링에 의존).

**ESP32 MITM 프록시**는 월패드와 실기기 사이에 끼어 이 문제를 해결합니다. ESP32가 유일한 마스터로 폴링하고, 월패드에는 캐시된 상태를 되쏘며, HA에는 EW11과 동일한 `:8899` 소켓을 흉내 냅니다. 이 통합의 **EV 호출 버튼**은 MITM 환경에서 안정적으로 동작합니다.

> 펌웨어·배선·OTA는 별도 레포에서 관리합니다 → **[imazu-wall-pad-mitm](https://github.com/WKDev/imazu-wall-pad-mitm)**
>
> (MITM 없이 EW11 직결로도 조명·콘센트·환풍기·보일러 등 기본 기능은 동작합니다. MITM은 버스 충돌 제거와 EV 호출 안정화를 위한 선택 사항입니다.)

## 크레딧

- 원작: [stkang/ha-component-imazu-wall-pad](https://github.com/stkang/ha-component-imazu-wall-pad) — 통합구성요소 기반 및 `wp-imazu` 프로토콜 라이브러리
- 포크 추가 기능: [WKDev](https://github.com/WKDev)

원작자를 후원하고 싶다면 [원본 레포](https://github.com/stkang/ha-component-imazu-wall-pad#현대-ht-imazu-wall-pad가-도움이-되셨나요)의 TOSS·카카오페이 QR을 이용하세요.

## 문의

네이버 [HomeAssistant 카페](https://cafe.naver.com/koreassistant)

[hacs-shield]: https://img.shields.io/badge/HACS-Custom-red.svg
[hacs-url]: https://github.com/hacs/integration
[version-shield]: https://img.shields.io/badge/version-1.2.0-blue.svg
