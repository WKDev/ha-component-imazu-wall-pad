# CLAUDE.md — ha-component-imazu-wall-pad

이마즈 월패드 RS485 ↔ Home Assistant 통합. ESP32 MITM 프록시로 버스 충돌 제거.
펌웨어는 별도 리포 `imazu-wall-pad-mitm`(WKDev, 로컬 `../imazu-wall-pad-mitm`)로 분리됨.
상세 설계/결정은 그 리포의 `context-notes.md` 참조.

## 현장 접속 정보 (MITM 운용 중)
- **ESP32 MITM IP: `192.168.0.96`**
- **HA 소켓(EW11 흉내): `:8899`** — HA가 보는 기기버스 스트림 미러. 클라이언트 3개까지 수용(스니퍼 붙여도 HA 안 끊김).
- **Telnet 라이브 프레임 탭: `:23`** — 양쪽 버스 전체 프레임. 방향 태그 `WP->`/`->WP`/`HA->`/`->HA`/`DEV~`.
- **웹 상태: `:80`** — uptime/rssi/heap/frame·byte 카운터.
- **RS485: 9600 8N1.**

## 프레임 포맷
`f7 LEN TYPE DEV CMD VTYPE SUB CHANGE [STATE...] CKSUM ee`
(byte: 0=f7 1=LEN 3=DEV 4=CMD 6=SUB). CKSUM = 헤더~STATE XOR.
- DEV: 19조명 1a디밍 1b가스 18보일러 1f콘센트 2a외출 2b환기 34엘베.
- CMD: 01=SCAN 02=CHANGE 04=STATUS. SUB 니블: 상위=방, 하위=서브(0=전체).

## 진단 도구 (별도 리포 `imazu-wall-pad-mitm/tools/`)
- `sniff_outlet.py <ESP32_IP>` — telnet 23 탭에서 콘센트(0x1f) 프레임만 추려 타임스탬프·방향·전원으로 출력. "누가 껐나" 진단용.
- `capture_ev.py <IP> [PORT]` — :8899에서 60초 캡처(EV 분석용).
