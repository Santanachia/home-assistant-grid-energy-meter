# HVAC Control v2 – Dokumentacja Flow Node-RED

> **Ważne:** Ten plik jest dokumentacją flow `hvac_control_flow.json`.  
> Przy każdej edycji flow należy zaktualizować ten plik.

---

## Architektura ogólna

Flow podzielony jest na dwie niezależne sekcje działające równolegle, co eliminuje race conditions:

1. **SECTION 1: TEMPERATURE CONTROL** – oblicza i ustawia docelową temperaturę dla każdego pokoju
2. **SECTION 2: HVAC MODE CONTROL** – zarządza trybami pracy (heat/cool/off) i quiet mode, z osobnymi ścieżkami dla klimatyzacji i grzejników

Obie sekcje korzystają ze wspólnej konfiguracji przechowywanej w `flow context` pod kluczem `hvac_config`, ładowanej z pliku `hvac_rooms_config.json`.

### Cooling policy (config-driven)

Cooling behavior is now explicitly described in room configuration:

- `cooling_policy: "scheduled"` – room uses an explicit `cool_schedule` window.
- `cooling_policy: "comfort"` – reserved for comfort-oriented cooling behavior (currently represented by an all-day schedule in config).

Current setup:

- `climate.klima_salon` → `cooling_policy: "comfort"` + all-day enabled schedule.
- `climate.klima_krystiana` → `cooling_policy: "comfort"` + all-day enabled schedule.
- `climate.klima_gabinet` → `cooling_policy: "scheduled"` + office schedule.
- `climate.klima_weroniki` → `cooling_policy: "comfort"` + all-day enabled schedule.
- `climate.klima_sypialnia` → `cooling_policy: "comfort"` + all-day enabled schedule.

---

## SEKCJA KONFIGURACYJNA

### Wyzwalacze inicjalizacji
- **Initialize on Deploy** – uruchamia się 10 sekund po wdrożeniu flow
- **Home Assistant Started** – uruchamia się po starcie HA (event `homeassistant_started`)

### Przepływ ładowania konfiguracji
1. **Read hvac_rooms_config.json** – odczytuje plik JSON z dysku
2. **Parse JSON** – parsuje treść pliku do obiektu
3. **Store Config in Flow Context** – waliduje strukturę, wczytuje stany z HA i zapisuje do flow context

#### Funkcja: Store Config in Flow Context
- Waliduje czy config zawiera `rooms` i `global_settings`
- Sprawdza dostępność stanów HA (`homeassistant.homeAssistant.states`)
- Dla każdego pokoju odczytuje `input_boolean.auto_hvac_<room>` i ustawia `auto_hvac_enabled`
- Wczytuje stany chorowania: `input_boolean.weronika_chora`, `input_boolean.krystian_chory`
- Aktualizuje `isSick` w pokojach `weroniki` i `krystiana`
- Aktualizuje `sickPeople` w salonie
- Po załadowaniu wyzwala **obydwie sekcje** jednocześnie

---

## SEKCJA 1: KONTROLA TEMPERATURY

### Wyzwalacze
| Wyzwalacz | Encje / wzorzec |
|---|---|
| **Every 15 min** (cron `0 */15 * * * *`) | – |
| **Temperature Triggers** | `input_select.ogrzewanie_.*`, `input_number.temp_.*`, `calendar.krystianbielecki16_gmail_com`, `calendar.santanachia_gmail_com`, `calendar.swieta_w_polsce` |
| **Po załadowaniu konfiguracji** | wyzwalane przez sekcję konfiguracyjną |

### Przepływ

```
Wyzwalacz
  → Trigger All Rooms (Temp)       — tworzy wiadomości dla każdego pokoju
  → Get Room Config (Temp)         — pobiera konfigurację pokoju + stan auto_hvac
  → Calculate Target Temperature   — oblicza docelową temperaturę
  ├─→ Update var.target_temp_*     — zapisuje wynik do encji var.target_temp_<room> w HA
  └─→ Set Climate Temperatures     — ustawia temperaturę na encjach climate (tylko jeśli różnica > 0.1°C)
        → Call HA Service (Temp)   → wyzwala Sekcję 2 (Mode)
```

### Globalne poziomy temperatur
Odczytywane z HA (z fallbackami):
- **Low**: `input_number.temp_low` (fallback: 16°C)
- **Mid**: `input_number.temp_mid` (fallback: 19°C)
- **Comfort**: `input_number.temp_comfort` (fallback: 21°C)

### Warunki globalne
- `homeOccupancy` – liczba osób w strefie `zone.home`
- `isWeekend` – sobota/niedziela LUB święto wg `calendar.swieta_w_polsce`
- `krystianChory` – `input_boolean.krystian_chory === 'on'`
- `weronikaChora` – `input_boolean.weronika_chora === 'on'`
- `goscie` – `input_boolean.goscie === 'on'`

---

### Obliczanie temperatury – pokój po pokoju

#### Salon (`input_select.ogrzewanie_salon`)

| Tryb | Warunek | Temperatura |
|---|---|---|
| Comfort | zawsze | Comfort |
| Eco | zawsze | Low |
| Auto | poza 6:00–22:00 | Low |
| Auto | nikt w domu | Low |
| Auto | ktoś chory LUB goście, 7:00–20:00 | Comfort |
| Auto | wieczór: weekend 6:00–20:00 / dzień roboczy 15:45–20:00 | Comfort |
| Auto | pozostałe godziny | Mid |

#### Pokój Krystiana (`input_select.ogrzewanie_krystian`)

> `climate.grzejnik_krystiana` – obsługuje wyłącznie tryby **heat/off** (`supports_preset: false`, `supports_off: true`).


| Tryb | Warunek | Temperatura |
|---|---|---|
| Comfort | poranek szkolny 6:00–7:15 (nie weekend) | Comfort + 1°C |
| Comfort | pozostałe | Comfort |
| Eco | zawsze | Low |
| Auto | nikt w domu LUB aktywny event kalendarza `krystianbielecki16` | Low |
| Auto | godziny szkolne 7:15–13:30 (śr/pt) lub 7:15–15:30 (inne dni), nie chory, nie weekend | Low |
| Auto | poranek szkolny 6:00–7:15 | Comfort + 1°C |
| Auto | wieczór roboczy 15:30–21:30 LUB weekend 6:00–21:30 | Comfort |
| Auto | pozostałe | Mid |

> Godziny końca szkoły: środa i piątek → 13:30, pozostałe dni → 15:30

#### Pokój Weroniki (`input_select.ogrzewanie_weronika`)

| Tryb | Warunek | Temperatura |
|---|---|---|
| Comfort | poranek szkolny 6:00–7:15 (nie weekend) | Comfort + 1°C |
| Comfort | pozostałe | Comfort |
| Eco | zawsze | Low |
| Auto | nikt w domu LUB godziny szkolne 7:15–15:30 (nie chora, nie weekend) | Low |
| Auto | poranek szkolny 6:00–7:15 | Comfort + 1°C |
| Auto | wieczór roboczy 15:30–21:30 LUB weekend 6:00–21:30 | Comfort |
| Auto | pozostałe | Mid |

#### Sypialnia (`input_select.ogrzewanie_sypialnia`)

| Tryb | Warunek | Temperatura |
|---|---|---|
| Comfort | poranek 5:20–7:15 (lub 5:20–8:15 w weekend) | Comfort + 1°C |
| Comfort | pozostałe | Comfort |
| Eco | zawsze | Low |
| Auto | nikt w domu LUB godziny robocze 7:15–16:00 (nie weekend) | Low |
| Auto | poranek (jak wyżej) | Comfort + 1°C |
| Auto | pozostałe | Mid - 1°C |

> Domyślny fallback: Mid - 1°C

#### Gabinet (`input_select.ogrzewanie_gabinet`)

| Tryb | Warunek | Temperatura |
|---|---|---|
| Comfort | zawsze | Comfort |
| Auto | goście 7:50–19:30 | Comfort |
| Auto | godziny pracy: ktoś w domu, nie weekend, 7:50–15:30 | Comfort |
| Auto | aktywny meeting w kalendarzu `santanachia_gmail_com` (ktoś w domu) | Comfort |
| Auto | goście poza 7:50–19:30 | Mid |
| Auto | pozostałe | Low |
| Eco (brak trybu) | – | Low |

#### Łazienka (bez `input_select`, tylko logika automatyczna)

| Warunek | Temperatura |
|---|---|
| Ktoś w domu, 20:00–22:00 | 24°C |
| Ktoś w domu i (ktoś chory LUB wieczór: weekend 6:00–20:00 / roboczy 15:45–20:00) | Comfort |
| Nikt w domu LUB poza 6:00–22:00 | Low |
| Pozostałe | Mid |

#### Walidacja temperatury
Każda obliczona temperatura jest sprawdzana: musi mieścić się w przedziale 8–30°C. W razie błędu używany jest fallback 19°C.

---

## SEKCJA 2: KONTROLA TRYBU HVAC

### Wyzwalacze
| Wyzwalacz | Encje / wzorzec |
|---|---|
| **Mode Triggers** | `zone.home`, `sensor.avg_temp_.*` |
| **Sick State Changes** | `input_boolean.weronika_chora`, `input_boolean.krystian_chory`, `input_boolean.goscie` |
| **Auto HVAC State Changes** | `input_boolean.auto_hvac_.*` |
| **Climate Attribute Changes** | `climate.klima_.*`, `climate.grzejnik_.*` – tylko gdy zmieni się atrybut `temperature` (filtr różnicy > 0.1°C) |
| **07:58 Daily (Gabinet)** | cron `58 07 * * 1-5` – dedykowane dla gabinetu |
| **Po załadowaniu konfiguracji / po zmianie temperatury** | wyzwalane przez Sekcję 1 |

### Przepływ

```
Wyzwalacz
  → [opcjonalnie] Update Sick State in Config / Handle Auto HVAC Toggle
  → Trigger All Rooms (Mode)     — tworzy wiadomości dla każdego pokoju
  → Get Room Config (Mode)       — pobiera konfigurację + odświeża stan auto_hvac
  → Auto HVAC Enabled? (switch)  — przepuszcza tylko jeśli auto_hvac = ON
  → Get Current State            — odczytuje temp bieżącą, docelową, zewnętrzną, occupancy
  → Calculate Season             — wyznacza sezon; output 1 = AC path, output 2 = Radiator path
  ├─ output 1 → Calculate Action → Apply Cooling Policy → Set AC Mode & Quiet ─┐
  └─ output 2 → Set Radiator Mode ──────────────────────┤
                                                        └→ Call HA Service (Mode)
```

### Funkcja: Update Sick State in Config
- Obsługuje `input_boolean.goscie` → wyzwala tryb dla `gabinet` i `salon`
- Obsługuje `input_boolean.weronika_chora` → aktualizuje `weroniki.isSick` i `salon.sickPeople.weronika`, wyzwala `weroniki` i `salon`
- Obsługuje `input_boolean.krystian_chory` → aktualizuje `krystiana.isSick` i `salon.sickPeople.krystian`, wyzwala `krystiana` i `salon`

### Funkcja: Handle Auto HVAC Toggle
- Wyodrębnia klucz pokoju z nazwy encji `input_boolean.auto_hvac_<room>`
- Aktualizuje `auto_hvac_enabled` w flow context
- Wyzwala przeliczenie trybu dla tego pokoju

### Funkcja: Calculate Season
Sprawdza najpierw `input_select.pora_roku`:

| Wartość `input_select.pora_roku` | Sezon operacyjny |
|---|---|
| `Zima` | `winter` (wymuszony) |
| `Lato` | `summer` (wymuszony) |
| `Przejściowy` | `transition` (wymuszony, docelowa temperatura zamrożona) |
| `Auto` (lub brak) | wyznaczany automatycznie wg temp zewnętrznej |

W trybie Auto:
| Temp zewnętrzna | Sezon operacyjny |
|---|---|
| < 15°C | `winter` (tryb grzania) |
| 15–22°C | `transition` (wszystko wyłączone) |
| > 22°C | `summer` (tryb chłodzenia) |

Dodatkowy **próg kalendarowy** (do celów informacyjnych):
- Marzec–sierpień (`dayOfYear` 60–243): próg grzania 10°C
- Wrzesień–luty: próg grzania 15°C

### Funkcja: Calculate Action

**Transition season:** wszystkie urządzenia `off`.

**Winter (grzanie):**
- `heat` jeśli: `current_temp < target_temp` AND (`ktoś w domu` OR pokój z chorą osobą)
- W przeciwnym razie: `off`

**Summer (chłodzenie):**
- `cool` jeśli: skonfigurowany `cool_schedule`, właściwy dzień i godzina, ktoś w domu, `current_temp > target_temp`
- W przeciwnym razie: `off`

**Quiet mode** (niezależnie od sezonu):
- `quiet_mode = true` gdy `|current_temp - target_temp| <= quiet_mode_hysteresis` (z global_settings)

### Funkcja: Set Radiator Mode
- Dotyczy encji pasujących do wzorca `grzejnik_*`
- **Zima (`winter`)** → `climate.set_hvac_mode: heat`
- **Inne sezony** → `climate.set_hvac_mode: off` (pomija encje z `supports_off: false`)
- Komenda wysyłana tylko jeśli aktualny tryb różni się od docelowego

### Funkcja: Set AC Mode & Quiet
- Dotyczy encji pasujących do wzorca `klima_*`
- Ustawia tryb pracy: `heat`, `cool` lub `off`
- Quiet mode (`switch.<name>_quiet`): zmieniany tylko gdy AC jest aktywne (heat lub cool)
  - Jeśli AC jest `off` – switch quiet pozostaje bez zmian
  - Komenda wysyłana tylko jeśli aktualny stan przełącznika różni się od docelowego

### Funkcja: Apply Cooling Policy
- Działa wyłącznie w sezonie `summer`
- Wybiera konfigurację AC na podstawie `cooling_policy` (lub fallback do pierwszej jednostki AC)
- Obsługiwane polityki:
  - `disabled` → zawsze `off`
  - `comfort` → `cool` gdy ktoś jest w domu i `current_temp > target_temp`
  - `scheduled` (domyślnie) → `cool` tylko gdy `cool_schedule.enabled`, dzień/godzina pasuje oraz spełnione są warunki `home` i `too hot`

---

## Encje Home Assistant używane przez flow

### Input selects (tryby pokoi)
- `input_select.ogrzewanie_salon`
- `input_select.ogrzewanie_krystian`
- `input_select.ogrzewanie_weronika`
- `input_select.ogrzewanie_sypialnia`
- `input_select.ogrzewanie_gabinet`

### Input numbers (globalne temperatury)
- `input_number.temp_low`
- `input_number.temp_mid`
- `input_number.temp_comfort`

### Input booleans
- `input_boolean.auto_hvac_<room>` – sterowanie automatyką pokoju
- `input_boolean.weronika_chora` – tryb chorego dla Weroniki
- `input_boolean.krystian_chory` – tryb chorego dla Krystiana
- `input_boolean.goscie` – tryb gości

### Kalendarze
- `calendar.swieta_w_polsce` – wykrywanie świąt
- `calendar.krystianbielecki16_gmail_com` – kalendarz Krystiana (eventy = szkoła/wyjścia)
- `calendar.santanachia_gmail_com` – kalendarz gabinetu (spotkania)

### Zmienne (var)
- `var.target_temp_<room>` – docelowa temperatura pokoju (zapis z Sekcji 1, odczyt w Sekcji 2)

### Sensory
- `sensor.avg_temp_outdoor` – temperatura zewnętrzna
- `zone.home` – liczba osób w domu

---

## SEKCJA 4: STEROWANIE POMPĄ OGRZEWANIA PODŁOGOWEGO I KOTŁEM CO (`boiler_pump_flow.json`)

Flow niezależny od reszty systemu HVAC. Decyduje czy pompa kotła CO (`switch.wifi_smart_switch`, `switch.quectel_matter_product`) powinna pracować, na podstawie stanu zaworów grzejnikowych i zapotrzebowania na ciepło w pokojach.

### Wyzwalacze
| Wyzwalacz | Encje / wzorzec |
|---|---|
| **Valve States Change** | `number.grzejnik_.*_valve_state` – zmiana stanu otwarcia zaworu dowolnego grzejnika |
| **Temperature Changes** | `sensor.avg_temp_.*` |
| **Pora Roku Change** | `input_select.pora_roku` – zmiana trybu sezonu |

Wszystkie wyzwalacze mają `outputInitially: true` – flow uruchamia się od razu po starcie Node-RED.

### Przepływ

```
Valve States Change ─┐
                     ├→ Check Conditions → Control Pump
Temperature Changes ─┘
```

### Funkcja: Check Conditions

**Nadpisanie sezonem:** jeśli `input_select.pora_roku === 'Lato'` → pompa natychmiast `turn_off`, pozostałe warunki nie są sprawdzane.

W pozostałych przypadkach oblicza trzy warunki:

| Warunek | Wartość progowa | Źródło danych |
|---|---|---|
| Temperatura zewnętrzna | < 15°C | `sensor.avg_temp_outdoor` |
| Suma otwarcia zaworów | > 15% | suma wszystkich `number.grzejnik_*_valve_state` |
| Zapotrzebowanie na ciepło | przynajmniej 1 pokój: `avg_temp < target_temp` | `sensor.avg_temp_<room>` vs `var.target_temp_<room>` |

Pokoje sprawdzane: `gabinet`, `weroniki`, `krystiana`, `sypialnia`, `salon`, `lazienka`.

**Pompa włączona (`turn_on`)** gdy WSZYSTKIE trzy warunki są spełnione jednocześnie.  
**Pompa wyłączona (`turn_off`)** gdy choćby jeden warunek nie jest spełniony.

### Encje sterowane
- `switch.wifi_smart_switch`
- `switch.quectel_matter_product`

---

## Global Temperature Settings (legacy, dla odniesienia)

- **Low**: `input_number.temp_low` (fallback 16°C)
- **Medium**: `input_number.temp_mid` (fallback 19°C)
- **Comfort**: `input_number.temp_comfort` (fallback 21°C)

### 1. Salon (Living Room)

#### Temperature Selection

- **Low (17°C)** when:

  - Mode is "Eco"
  - In "Auto" mode AND:
    - Time is outside 6:00-22:00
    - Nobody is home
- **Comfort (22°C)** when:

  - Mode is "Comfort"
  - In "Auto" mode AND:
    - Someone is sick AND time is between 7:00-20:00
    - During evening hours (weekends: 6:00-20:00, workdays: 17:00-20:00)
- **Medium (20°C)** in all other cases

### 2. Krystian's Room

#### Temperature Selection

- **Low (17°C)** when:

  - Mode is "Eco"
  - In "Auto" mode AND:
    - Nobody home OR
    - Calendar event active OR
    - During school hours (7:15-17:00) on workdays (if not sick)
- **Comfort+1 (23°C)** when:

  - Mode is "Comfort" AND morning prep time (6:00-7:15) on workdays
  - In "Auto" mode during morning prep
- **Comfort (22°C)** when:

  - Mode is "Comfort" (outside morning hours)
  - In "Auto" mode AND:
    - Evening time on workdays (17:00-22:30)
    - Weekend active hours (6:00-22:30)
- **Medium (20°C)** in all other cases

### 3. Weronika's Room

#### Temperature Selection

Similar to Krystian's room but with her specific conditions:

- **Low (17°C)** when:

  - Mode is "Eco"
  - In "Auto" mode AND:
    - Nobody home OR
    - During school hours (7:15-17:00) on workdays (if not sick)
- **Comfort+1 (23°C)** when:

  - Mode is "Comfort" AND morning prep time (6:00-7:15) on workdays
  - In "Auto" mode during morning prep
- **Comfort (22°C)** when:

  - Mode is "Comfort" (outside morning hours)
  - In "Auto" mode AND:
    - Evening time on workdays (17:00-22:30)
    - Weekend active hours (6:00-22:30)
- **Medium (20°C)** in all other cases

### 4. Sypialnia (Bedroom)

#### Temperature Selection

- **Low (17°C)** when:

  - Mode is "Eco"
  - In "Auto" mode AND:
    - Nobody home OR
    - Work hours on workdays (7:15-17:00)
- **Comfort+1 (23°C)** when:

  - Mode is "Comfort" during morning hours
  - In "Auto" mode during wake-up time (5:20-7:15 workdays, 5:20-8:15 weekends)
- **Medium-1 (18°C)** when:

  - Default temperature outside other conditions

### 5. Gabinet (Office)

#### Temperature Selection

- **Low (17°C)** by default
- **Comfort (22°C)** when:

  - Mode is "Comfort"
  - In "Auto" mode AND:
    - Guests present between 7:50-20:30 OR
    - Work hours (7:50-15:30) on workdays with someone home OR
    - Calendar meeting scheduled and someone is home
- **Medium (20°C)** when:

  - Guests present outside 7:50-20:30

### 6. Łazienka (Bathroom)

#### Temperature Selection

- **High (24°C)** when:

  - Someone is home AND evening period (20:00-22:00)
- **Comfort (22°C)** when:

  - Someone is home AND:
    - Someone is sick OR
    - Active hours (weekends: 6:00-20:00, workdays: 17:00-20:00)
- **Low (17°C)** when:

  - Nobody home OR
  - Outside hours (22:00-6:00)
- **Medium (20°C)** in all other cases

## HVAC Activation Rules

The system will activate heating/cooling based on:

### 1. Season Determination

- **Winter**: outdoor temp < winter_threshold
- **Summer**: outdoor temp > summer_threshold
- **Transition**: temperatures between thresholds

### 2. Winter Heating Activation

Heating turns ON when:

- Current temperature < Target temperature AND
- Either someone is home OR person in room is sick
- Uses quiet mode when temperature difference ≤ quiet_mode_hysteresis

### 3. Summer Cooling Activation

Cooling turns ON when:

- Room has cooling schedule enabled (`cool_schedule.enabled: true`)
- Within scheduled days and hours
- Someone is home
- Current temperature > Target temperature
- Uses quiet mode when temperature difference ≤ quiet_mode_hysteresis

Practical note:

- Weronika room now has an all-day schedule (`00:00:00`–`23:59:59`, all days), so it is no longer blocked by missing cooling schedule.
