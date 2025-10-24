# Instrukcja migracji HVAC z Home Assistant do Node-RED

## 📋 Przegląd

Ten dokument opisuje jak przenieść automatyzacje HVAC z Home Assistant YAML do Node-RED.

**Zastępowane automatyzacje:**

- ✅ Auto HVAC Salon (id: 1671263393584)
- ✅ Auto HVAC Krystiana (id: 1671295337992)
- ✅ Auto HVAC Weroniki (id: 1671296120028)
- ✅ Auto HVAC Sypialnia (id: 1671297430711)
- ✅ Auto HVAC Gabinet (id: 1671297713339)
- ✅ Auto Temp Salon
- ✅ Auto Temp Krystiana
- ✅ Auto Temp Weroniki
- ✅ Auto Temp Sypialnia
- ✅ Auto Temp Gabinet
- ✅ Auto Temp Łazienka

**Zastępowane helpery:**

- ✅ sensor.avg_temp_salon
- ✅ sensor.avg_temp_krystiana
- ✅ sensor.avg_temp_weroniki
- ✅ sensor.avg_temp_sypialnia
- ✅ sensor.avg_temp_gabinet
- ✅ sensor.avg_temp_lazienka
- ✅ sensor.docelowa_temperatura_salon
- ✅ sensor.docelowa_temperatura_krystiana
- ✅ sensor.docelowa_temperatura_weroniki
- ✅ sensor.docelowa_temperatura_sypialnia
- ✅ sensor.docelowa_temperatura_gabinet
- ✅ sensor.docelowa_temperatura_lazienka

**Korzyści:**

- 🎯 Jedna uniwersalna logika zamiast 5 identycznych automatyzacji
- 🔧 Łatwiejsza konfiguracja i utrzymanie
- 📊 Wizualizacja logiki w Node-RED
- ⚡ Szybsze wprowadzanie zmian
- 📝 Centralna konfiguracja w pliku JSON

---

## BACKUP istniejącego flow (jeśli aktualizujesz):

**WAŻNE:** Jeśli masz już działający flow HVAC, zrób backup PRZED aktualizacją!

1. W Node-RED otwórz zakładkę **"HVAC Control"** (lub jak się nazywa)
2. Zaznacz wszystkie węzły (Ctrl+A / Cmd+A)
3. Kliknij **Menu → Export**
4. Wybierz **Download**
5. Zapisz jako `hvac_control_flow_BACKUP_2025-10-22.json`
6. Przechowaj w bezpiecznym miejscu (np. `/config/backups/`)

Teraz możesz bezpiecznie aktualizować!

---

## 📥 Krok 4: Import flow do Node-RED

### 4A. Nowa instalacja (pierwsze uruchomienie):

1. Otwórz Node-RED (zazwyczaj `http://homeassistant.local:1880`)
2. Kliknij **Menu** (3 paski w prawym górnym rogu) → **Import**
3. Kliknij **select a file to import**
4. Wybierz `/config/node-red/hvac_control_flow.json`
5. Kliknij **Import**
6. Zobaczysz nową zakładkę **"HVAC Control"**

### 4B. Aktualizacja istniejącego flow:

Jeśli już masz działający flow i chcesz go zaktualizować:

**Metoda 1: Zastąpienie całego flow (ZALECANE)**

1. W Node-RED otwórz zakładkę **"HVAC Control"**
2. Zaznacz wszystkie węzły (Ctrl+A lub Cmd+A)
3. Naciśnij **Delete**
4. Kliknij **Menu → Import**
5. Wybierz `/config/node-red/hvac_control_flow.json`
6. Kliknij **Import**
7. **WAŻNE:** Skonfiguruj ponownie połączenie z Home Assistant (patrz Krok 5)
8. Kliknij **Deploy**

**Metoda 2: Usunięcie zakładki i reimport (dla pewności)**

1. Kliknij podwójnie na nazwę zakładki **"HVAC Control"**
2. Kliknij **Delete** (czerwony przycisk)
3. Potwierdź usunięcie
4. Teraz wykonaj kroki z sekcji 4A (import od nowa)
5. Kliknij **Deploy**

**Uwaga:** Po aktualizacji musisz ponownie skonfigurować serwer Home Assistant w węzłach!

---

## ⚙️ Krok 5: Konfiguracja Home Assistant Server w Node-RED

Dla każdego węzła Home Assistant (czerwone ikony):

1. Kliknij dwukrotnie na węzeł
2. W polu "Server" kliknij ikonę ołówka
3. Wpisz:
   - **Name**: Home Assistant
   - **Base URL**: `http://homeassistant.local:8123` (lub Twój URL)
4. Kliknij **Add**
5. Powtórz dla wszystkich węzłów

**LUB** użyj istniejącej konfiguracji serwera jeśli już masz Node-RED.

---

## 🧪 Krok 6: Test flow

1. W Node-RED kliknij **Deploy**
2. Sprawdź czy nie ma błędów (czerwone ikony pod węzłami)
3. Włącz debugowanie:
   - Dodaj węzeł **debug** podłączony do różnych punktów
   - Obserwuj zakładkę **Debug** po prawej stronie

### Test ręczny:

Kliknij kwadracik po lewej stronie węzła "Initialize on Deploy" aby wymuszić przetworzenie wszystkich pomieszczeń.

---

## ⏸️ Krok 7: Wyłączenie starych automatyzacji w Home Assistant

**WAŻNE:** Najpierw przetestuj Node-RED przez kilka dni przed całkowitym usunięciem!

### Tymczasowe wyłączenie (zalecane na początek):

W Home Assistant przejdź do **Settings → Automations & Scenes** i wyłącz:

- [X] Auto HVAC Salon
- [X] Auto HVAC Krystiana
- [X] Auto HVAC Weroniki
- [X] Auto HVAC Sypialnia
- [X] Auto HVAC Gabinet
- [X] Auto Temp Salon
- [X] Auto Temp Krystiana
- [X] Auto Temp Weroniki
- [X] Auto Temp Sypialnia
- [X] Auto Temp Gabinet
- [X] Auto Temp Łazienka

**Nie usuwaj ich jeszcze!** Zostaw wyłączone przez 1-2 tygodnie.

### Usunięcie helperów template (po testach):

W pliku `/config/configuration.yaml` (lub w osobnych plikach template) usuń sensory:

- `sensor.avg_temp_salon`
- `sensor.avg_temp_krystiana`
- `sensor.avg_temp_weroniki`
- `sensor.avg_temp_sypialnia`
- `sensor.avg_temp_gabinet`
- `sensor.avg_temp_lazienka`
- `sensor.docelowa_temperatura_salon`
- `sensor.docelowa_temperatura_krystiana`
- `sensor.docelowa_temperatura_weroniki`
- `sensor.docelowa_temperatura_sypialnia`
- `sensor.docelowa_temperatura_gabinet`
- `sensor.docelowa_temperatura_lazienka`

**Te sensory nie są już potrzebne** - Node-RED oblicza wszystko dynamicznie!

### Trwałe usunięcie (po testach):

Edytuj plik `/config/automations.yaml` i usuń automatyzacje z ID:

- `1671263393584` (Auto HVAC Salon)
- `1671295337992` (Auto HVAC Krystiana)
- `1671296120028` (Auto HVAC Weroniki)
- `1671297430711` (Auto HVAC Sypialnia)
- `1671297713339` (Auto HVAC Gabinet)

Oraz usuń automatyzacje `Auto Temp *`:
- Auto Temp Salon
- Auto Temp Krystiana
- Auto Temp Weroniki
- Auto Temp Sypialnia
- Auto Temp Gabinet
- Auto Temp Łazienka

---

## 🔍 Krok 8: Weryfikacja działania

### Sprawdź logi Node-RED:

1. W zakładce Debug obserwuj aktywność
2. Zmień temperaturę docelową w jednym z pomieszczeń
3. Powinieneś zobaczyć wykonywane akcje

### Sprawdź stany urządzeń:

W Home Assistant → **Developer Tools → States** sprawdź:

- Stan klimatyzacji (`climate.klima_*`)
- Stan przełączników quiet (`switch.klima_*_quiet`)
- Temperatury aktualne i docelowe

---

## 🛠️ Dostosowywanie konfiguracji

### Zmiana parametrów - TERAZ WBUDOWANE W FLOW!

**Konfiguracja jest teraz częścią flow Node-RED.** Aby ją zmienić:

1. W Node-RED kliknij dwukrotnie na węzeł **"Load Config (Embedded)"**
2. W oknie edycji zobaczysz kod JavaScript z obiektem `config`
3. Edytuj wartości bezpośrednio w kodzie
4. Kliknij **Done**
5. Kliknij **Deploy**
6. Kliknij węzeł **"Initialize on Deploy"** aby załadować nową konfigurację

### Przykład - zmiana progów temperatur:

W węźle znajdź sekcję:

```javascript
"global_settings": {
  "outdoor_temp_sensor": "sensor.termometr_temperature",
  "outdoor_temp_fallback": "weather.zaciszna",
  "outdoor_temp_fallback_attribute": "temperature",
  "winter_threshold": 15,     // ← Zmień próg zimy
  "summer_threshold": 22,     // ← Zmień próg lata
  "quiet_mode_hysteresis": 1  // ← Histereza trybu cichego
}
```

**Jak działa odczyt temperatury zewnętrznej:**

1. Najpierw próbuje pobrać wartość z `sensor.termometr_temperature`
2. Jeśli sensor jest niedostępny (`unavailable`/`unknown`), używa `weather.zaciszna` → atrybut `temperature`
3. To zapewnia ciągłość działania nawet gdy czujnik zewnętrzny jest offline

### Dodanie nowego pomieszczenia:

W pliku `hvac_rooms_config.json` znajdź sekcję `"rooms"` i dodaj:

```json
"nowy_pokoj": {
  "name": "Nowy Pokój",
  "climate_entities": [
    "climate.klima_nowy",
    "climate.grzejnik_nowy"
  ],
  "quiet_switch": "switch.klima_nowy_quiet",
  "device_id": "xxx",
  "hvac_mode": "heat_only",
  "supports_cool": false
}
```

**Ważne:**

- Dodaj przecinek po poprzednim pokoju!
- Temperatury są pobierane **automatycznie** z `climate_entities` (atrybut `current_temperature`)
- Temperatura docelowa jest **obliczana dynamicznie** w Node-RED (nie potrzeba sensora)
- Dodaj odpowiednią funkcję `calculateNowyPokojTemp()` w węźle "Calculate Target Temperature"

### Zmiana harmonogramu Gabinetu (klimatyzacja):

W węźle "Load Config (Embedded)" znajdź sekcję gabinetu i zmień:

```javascript
"cool_schedule": {
  "enabled": true,
  "days": [1, 2, 3, 4, 5],  // 0=niedziela, 1=poniedziałek, 6=sobota
  "start_time": "07:50:00",  // ← Zmień godzinę rozpoczęcia
  "end_time": "15:30:00"     // ← Zmień godzinę zakończenia
}
```

Po każdej zmianie konfiguracji:

1. Kliknij **Done**
2. Kliknij **Deploy**
3. Kliknij węzeł **"Initialize on Deploy"**

---

## ℹ️ Jak działa system

### Odczyt temperatury zewnętrznej (outdoor temp):

System wykorzystuje mechanizm **failover** dla temperatury zewnętrznej:

**Triggery (węzeł "Outdoor Temp"):**

- Monitoruje `sensor.termometr_temperature` (główny czujnik)
- Monitoruje `weather.zaciszna` (backup)
- Reaguje na zmianę któregokolwiek z nich

**Logika odczytu (węzeł "Get Current State"):**

```
┌─────────────────────────────────────┐
│ Próba #1: sensor.termometr_temperature │
└──────────────┬──────────────────────┘
               │
               ├─ Dostępny? ───────────> Użyj tej wartości ✓
               │
               └─ Niedostępny/Unknown? 
                        │
                        ▼
         ┌──────────────────────────────┐
         │ Próba #2: weather.zaciszna   │
         │ (atrybut: temperature)       │
         └──────────────────────────────┘
```

**Przykłady stanów:**

- `sensor.termometr_temperature = 18.5` → używa 18.5°C
- `sensor.termometr_temperature = unavailable` → sprawdza `weather.zaciszna.temperature`
- `sensor.termometr_temperature = unknown` → sprawdza `weather.zaciszna.temperature`

To zapewnia, że system:

1. **Reaguje na zmiany** obu sensorów
2. **Zawsze ma dostęp** do temperatury zewnętrznej
3. **Automatycznie przełącza się** na backup gdy główny czujnik offline

### Logika sezonowa:

- **Zima** (outdoor temp < 15°C): Tryb ogrzewania (heat)
- **Lato** (outdoor temp > 22°C): Tryb klimatyzacji (cool) - tylko Gabinet
- **Przejściowy** (15-22°C): System wyłączony

---

## 🐛 Rozwiązywanie problemów

### Błąd: "HVAC config not loaded"

**Rozwiązanie:**

1. Sprawdź czy węzeł "Load Config (Embedded)" istnieje w flow
2. Kliknij na niego i sprawdź czy zawiera kod z obiektem `config`
3. Kliknij węzeł "Initialize on Deploy" aby załadować konfigurację
4. Sprawdź w zakładce Debug czy nie ma innych błędów

### Automatyzacja nie reaguje na zmiany

**Rozwiązanie:**

1. Sprawdź czy węzły "state-changed" są podłączone do serwera HA
2. Włącz debug i obserwuj czy przychodzą zdarzenia
3. Sprawdź filtry entity_id w węzłach

### Klimatyzacja włącza się w nocy (Gabinet)

**Rozwiązanie:**
Sprawdź harmonogram w JSON - `cool_schedule.start_time` i `end_time`

---

## 📊 Monitoring

### Dodaj węzeł debug do monitorowania:

1. Przeciągnij węzeł **debug** z palety po lewej
2. Podłącz do węzła "Determine Season & Action"
3. Ustaw output na `msg.action` i `msg.season`
4. Deploy i obserwuj zakładkę Debug

---

## 🔄 Rollback (powrót do starych automatyzacji)

Jeśli coś pójdzie nie tak:

1. W Node-RED usuń lub wyłącz flow "HVAC Control"
2. W Home Assistant włącz z powrotem stare automatyzacje
3. Restart Home Assistant

---

## ✅ Checklist końcowy

Po pełnej migracji:

- [ ] Node-RED działa przez min. 2 tygodnie bez problemów
- [ ] Wszystkie pomieszczenia reagują prawidłowo
- [ ] Tryb quiet działa poprawnie
- [ ] Klimatyzacja Gabinetu włącza się tylko w określonych godzinach
- [ ] Usunięte stare automatyzacje z `automations.yaml`
- [ ] Utworzony backup konfiguracji

---

## 💡 Dodatkowe usprawnienia (opcjonalne)

### 1. Dashboard Node-RED dla HVAC:

Użyj `node-red-dashboard` aby stworzyć panel kontrolny z:

- Aktualnymi temperaturami
- Stanami HVAC
- Przełącznikami ręcznej kontroli

### 2. Notyfikacje:

Dodaj węzeł `notify` aby otrzymywać powiadomienia gdy:

- Temperatura spadnie poniżej/wzrośnie powyżej progu
- HVAC nie może osiągnąć docelowej temperatury
- Wykryto problem z czujnikiem

### 3. Statystyki:

Zbieraj dane o:

- Czasie pracy HVAC w każdym pomieszczeniu
- Średnich temperaturach
- Zużyciu energii

---

## 📞 Wsparcie

W razie problemów:

1. Sprawdź logi Node-RED
2. Sprawdź logi Home Assistant
3. Użyj debugowania w Node-RED
4. Sprawdź czy wszystkie entity_id są poprawne

---

## 📝 Changelog

- **2025-10-22**: Utworzenie flow Node-RED zastępującego 5 automatyzacji HVAC
  - Zunifikowana logika dla wszystkich pomieszczeń
  - Centralna konfiguracja w JSON
  - Wsparcie dla ogrzewania i klimatyzacji
