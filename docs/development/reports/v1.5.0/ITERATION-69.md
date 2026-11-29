# Итерация 69 — Frontend Resilience & A11y (KI-071…KI-073)

**Дата:** 2026-11-29
**Статус:** ✅ завершена — Zod-валидация, таймауты/retry, клавиатура/фокус,
компонентные тесты; отчёт по RULES §2.18 (7 разделов).
**Ветка:** `iter/69-frontend-resilience` (от `main` @ `22c5a2a`).
**Коммиты:** `ac42a67` (zod + jsdom/Testing Library), `1e942b4` (код/тесты),
docs-коммит.

**Исходное состояние.** Аудит best practices (итерация 67) зафиксировал
KI-071…KI-073 как High-пробелы фронтенда: `JSON.parse as T`, отсутствие
клавиатуры/фокуса, таймаутов/retry и компонентных тестов. Решение Владельца:
итерация 69 с этими тремя KI; T-104b — добучение, затем пересмотр порога.

---

## 1. Файлы (+/-)

### Новые

| Файл | Назначение |
| :--- | :--- |
| `web/src/schemas.ts` | Zod-схемы всех ответов API и SSE-событий |
| `web/src/test/setup.ts` | jsdom-полифиллы, jest-dom, cleanup, i18n |
| `web/src/schemas.test.ts` | 7 тестов схем и forward-compatibility |
| `web/src/api.retry.test.ts` | 4 теста retry/backoff/timeout |
| `web/src/api.validation.test.ts` | 5 тестов невалидных ответов/схем |
| `web/src/components/MoveList.test.tsx` | 2 теста roving tabindex/стрелок |
| `web/src/components/UsageBadge.test.tsx` | 2 теста focus trap/Escape/возврата |
| `web/src/components/ProfileMenu.test.tsx` | 2 теста стрелок/Home/End/Escape |
| `docs/development/reports/iteration-69/STEP-00_SETUP.md` | Шаг 0: зависимости |
| `docs/development/reports/iteration-69/STEP-01_KI071_073.md` | Шаг 1: реализация |
| `docs/development/reports/iteration-69/STEP-02_QA_DOCS.md` | Шаг 2: проверки/доки |
| `docs/development/reports/v1.5.0/ITERATION-69.md` | Этот отчёт |

### Изменённые

| Файл | Изменение |
| :--- | :--- |
| `web/src/api.ts` | `requestJson`/`requestVoid`, Zod-валидация, таймауты, retry, SSE-таймауты |
| `web/src/components/MoveList.tsx` | roving tabindex, Arrow/Home/End, scrollIntoView |
| `web/src/components/EvalGraph.tsx` | `role="slider"`, aria-values, клавиатура |
| `web/src/components/AnalysisWorkspace.tsx` | глобальные клавиши, focusable-доска, sr-only live |
| `web/src/components/UsageBadge.tsx` | Escape, focus trap, начальный/возвратный фокус |
| `web/src/components/ProfileMenu.tsx` | стрелки/Home/End, roving tabindex, возврат фокуса |
| `web/src/components/Layout.tsx` | skip-link, `#main-content`, синхронизация `lang`, i18n label |
| `web/src/components/ChatPanel.tsx` | откат оптимистичного сообщения, `role="alert"`, sr-only status |
| `web/src/components/NavigationControls.tsx` | `aria-keyshortcuts` |
| `web/src/i18n.ts`, `web/src/styles.css` | строки, `.skip-link`, `.sr-only`, focus-ring, reduced-motion |
| `web/vite.config.ts`, `web/package.json` | jsdom, coverage-v8, скрипты, порог 40% (baseline) |
| `docs/CHANGELOG.md`, `README.md`, `KNOWN_ISSUES.md`, `RELEASES.md` | статусы/счётчики |

**Не трогались:** backend, схема БД, Playwright-сценарии (кроме прогона).

---

## 2. Покрытие

| Слой | Тест | Проверено |
| :--- | :--- | :--- |
| Unit | `schemas.test.ts` (7) | валидные/невалидные payload, enum/типы, `z.looseObject` сохраняет новые поля, опциональные поля старых фикстур |
| Unit | `api.retry.test.ts` (4) | GET retry на 503, POST без retry, 422 без retry, `TimeoutError` → `code=timeout` |
| Unit | `api.validation.test.ts` (5) | битый JSON, неверная схема, сохранение `engine_wall_time_ms`, пустой 204, login с невалидным user |
| Component | `MoveList.test.tsx` (2) | один tab-элемент, `aria-current`, Arrow/Home/End |
| Component | `UsageBadge.test.tsx` (2) | фокус на «Закрыть», Escape/возврат, Tab-trap |
| Component | `ProfileMenu.test.tsx` (2) | Arrow/Home/End, циклический обход, Escape/возврат |
| E2E | mocked Playwright | 68 passed (desktop + mobile), DOM-контракт сохранён |

---

## 3. Результаты

| Проверка | Команда | Результат |
| :--- | :--- | :--- |
| Типы | `pnpm --dir web typecheck` | 0 ошибок |
| Сборка | `pnpm --dir web build` | `✓ built in 11.92s` |
| Unit/component | `pnpm --dir web test` | **154 passed** (19 файлов) |
| Coverage | `pnpm --dir web test:coverage` | 43.07% (порог 40%) |
| E2E | `pnpm --dir web test:e2e` | **68 passed** (40.0 s) |
| Backend | не трогался | 1511 passed в итерации 68 |

---

## 4. Smoke

```text
Клавиатура: фокус на списке ходов → ArrowRight/ArrowLeft/Home/End
  переключают ход и фокус остаётся на активной кнопке.
График: Tab → role=slider → ArrowRight двигает selectedPly, End → последний.
Доска: Tab на board-keyboard → ArrowLeft/Right/Home/End.
Модалка лимита: открыть → фокус на «Закрыть»; Tab циклится; Escape закрывает
  и возвращает фокус на usage-badge.
Меню профиля: ArrowDown открывает и фокусирует первый пункт; Home/End/стрелки;
  Escape закрывает и возвращает фокус.
Skip-link: Tab в начале страницы → «Перейти к содержимому» → Enter → #main-content.
Язык: переключение RU/EN меняет document.documentElement.lang.
API: битый JSON → ApiError invalid_response; GET 503×2 → успех после retry.
```

---

## 5. Что не так

- **Coverage `web/src` 43%** при цели 60% (RULES §4.4): страницы (`HomePage`,
  `ProfilePage`, `HistoryPage`, auth/billing) не покрыты. Порог в конфиге
  временно 40%, повышение — KI-074.
- **Axe/pa11y не добавлены:** клавиатура и фокус покрыты компонентными тестами,
  но автоматический a11y-сканер — улучшение KI-074.
- **SSE retry:** повторяется только connect-фаза/сетевые ошибки до первого
  `delta`; после начала текста повтор запрещён (дубли). Idle-таймаут 60 с
  может быть мал для очень медленной локальной модели — настраивается кодом.
- **POST retry:** по умолчанию не повторяется; клиент не шлёт `Idempotency-Key`
  (KI-068 на бэкенде готов, интеграция заголовка — отдельная задача).
- KI-063…KI-065 и KI-074 остаются открытыми; T-104b — добучение.

---

## 6. Новые KI

Новых нет: KI-071…KI-073 закрыты. Итог реестра: **74 записи — 26 Open / 48 Closed**.

---

## 7. Обоснование

- **Zod на границе `requestJson`, а не в каждом вызове:** одна точка гарантирует,
  что новый JSON-эндпоинт нельзя добавить без схемы; `requestVoid` — для 204.
- **`z.looseObject`, не `z.object`:** бэкенд уже отдаёт `engine_wall_time_ms`,
  `selected_ply`, `illegal`; строгий object вырезал бы их и сломал forward-compat.
- **Roving tabindex, не `aria-activedescendant`:** нативные `<button>` сохраняют
  семантику и озвучку; e2e-селекторы и DOM-порядок не меняются.
- **SSE-таймауты раздельные:** общий timeout на `fetch` оборвал бы долгую
  генерацию; connect- и idle-таймауты решают разные сбои.
- **POST без retry:** анализ/комментарий дорогие и неидемпотентны без
  `Idempotency-Key`; повтор GET безопасен.
- **Порог coverage 40%, не 60%:** baseline после компонентных тестов 43%;
  включать 60% при непокрытых страницах — значит либо ломать CI, либо писать
  фиктивные тесты. Цель 60% зафиксирована в KI-074.
