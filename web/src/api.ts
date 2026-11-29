import type { z } from "zod";

import {
  analyzeResponseSchema,
  authUserSchema,
  billingSessionResponseSchema,
  chatResponseSchema,
  commentaryResponseSchema,
  editedCommentarySchema,
  emailVerificationResponseSchema,
  gameListSchema,
  loginResponseSchema,
  messageResponseSchema,
  refreshResponseSchema,
  registerResponseSchema,
  streamDeltaSchema,
  streamDoneSchema,
  streamErrorSchema,
  streamMetaSchema,
  usageResponseSchema,
} from "./schemas";
import { getAuthState } from "./stores/authStore";
import type {
  AnalyzeResponse,
  AuthUser,
  BillingSessionResponse,
  ChatHistoryItem,
  ChatResponse,
  CommentaryResponse,
  EditedCommentary,
  EmailVerificationResponse,
  GameListItem,
  Level,
  LoginResponse,
  MessageResponse,
  RefreshResponse,
  RegisterResponse,
  UsageResponse,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

/** KI-073: таймауты и retry (только для безопасных/transient запросов). */
const DEFAULT_TIMEOUT_MS = 20_000;
const REFRESH_TIMEOUT_MS = 10_000;
const STREAM_CONNECT_TIMEOUT_MS = 15_000;
const STREAM_IDLE_TIMEOUT_MS = 60_000;
const RETRY_ATTEMPTS = 2;
const RETRY_BASE_MS = 300;

export interface RequestOptions {
  timeoutMs?: number;
  /** Дополнительные повторы (по умолчанию — только для GET/HEAD/OPTIONS). */
  retry?: number;
  retryBaseMs?: number;
}

/**
 * Эти эндпоинты сами выдают/обновляют токены либо отвечают 401 не из-за
 * истёкшего access-токена — refresh для них запрещён.
 */
const NO_REFRESH_PATHS = new Set([
  "/auth/login",
  "/auth/register",
  "/auth/refresh",
  // KI-055: токен из письма проверяется как есть; 401 означает «токен
  // недействителен», а не «access истёк» — refresh только маскировал бы это.
  "/auth/verify-email",
  "/auth/forgot-password",
  "/auth/reset-password",
  // T-082: 401 с code invalid_credentials — это неверный текущий пароль,
  // а не протухший access-токен; повтор после refresh заново отправлял бы
  // неверный пароль (и мог бы дважды считать попытку).
  "/auth/change-password",
]);

/** Путь без query-строки — `verify-email` приходит с `?token=…`. */
function isNoRefreshPath(path: string): boolean {
  return NO_REFRESH_PATHS.has(path.split("?")[0]);
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(
    message: string,
    status: number,
    code: string | null,
    options?: { cause?: unknown },
  ) {
    super(message, options);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function combineSignals(
  ...signals: Array<AbortSignal | null | undefined>
): AbortSignal | undefined {
  const present = signals.filter((signal): signal is AbortSignal => !!signal);
  if (present.length <= 1) {
    return present[0];
  }
  return AbortSignal.any(present);
}

function sleep(ms: number, signal?: AbortSignal | null): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException("Aborted", "AbortError"));
      return;
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    function onAbort(): void {
      clearTimeout(timer);
      reject(new DOMException("Aborted", "AbortError"));
    }
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

async function readWithTimeout(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  timeoutMs: number,
): Promise<ReadableStreamReadResult<Uint8Array>> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<never>((_, reject) => {
    timer = setTimeout(() => {
      void reader.cancel().catch(() => undefined);
      reject(new ApiError("Поток не отвечает", 504, "stream_idle"));
    }, timeoutMs);
  });
  try {
    return await Promise.race([reader.read(), timeout]);
  } finally {
    clearTimeout(timer);
  }
}

function isRetryable(error: unknown): error is ApiError {
  return (
    error instanceof ApiError &&
    (error.status === 0 || error.status === 429 || error.status >= 500)
  );
}

async function send(
  path: string,
  init: RequestInit | undefined,
  accessToken: string | null,
  timeoutMs: number = DEFAULT_TIMEOUT_MS,
): Promise<Response> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...((init?.headers as Record<string, string> | undefined) ?? {}),
  };
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }
  const timeout = AbortSignal.timeout(timeoutMs);
  try {
    return await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      // Refresh-токен приходит/уходит только HttpOnly cookie (KI-037).
      credentials: "include",
      signal: combineSignals(init?.signal, timeout),
    });
  } catch (cause) {
    // Пользовательский stop (AbortController) — не ошибка сети: пробрасываем.
    if (init?.signal?.aborted) {
      throw cause;
    }
    if (cause instanceof DOMException) {
      if (cause.name === "TimeoutError" || cause.name === "AbortError") {
        throw new ApiError("Превышено время ожидания ответа API", 0, "timeout");
      }
    }
    throw new ApiError("Сервер недоступен. Проверьте, запущен ли API.", 0, null);
  }
}

async function throwForResponse(response: Response): Promise<never> {
  let detail = `HTTP ${response.status}`;
  let code: string | null = null;
  try {
    const body = (await response.json()) as { detail?: string; code?: string };
    detail = body.detail ?? detail;
    code = body.code ?? null;
  } catch {
    // Тело не JSON — оставляем HTTP-статус.
  }
  throw new ApiError(detail, response.status, code);
}

function invalidResponse(response: Response, cause: unknown): never {
  // В dev видно причину (Zod issues), пользователю — короткое сообщение.
  if (import.meta.env.DEV) {
    console.error("[api] invalid response", cause);
  }
  throw new ApiError(
    "Сервер вернул некорректный ответ",
    response.status,
    "invalid_response",
    { cause },
  );
}

function parseJson<T>(
  text: string,
  schema: z.ZodType<T>,
  response: Response,
): T {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch (cause) {
    invalidResponse(response, cause);
  }
  const result = schema.safeParse(data);
  if (!result.success) {
    invalidResponse(response, result.error);
  }
  return result.data;
}

/**
 * Один общий refresh на все запросы: параллельные 401 ждут один и тот же
 * промис, после успеха сессия обновляется в authStore. Refresh-токен браузер
 * отправляет сам в HttpOnly cookie (`credentials: "include"`), тела нет.
 */
let refreshPromise: Promise<RefreshResponse> | null = null;

async function performRefresh(): Promise<RefreshResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      credentials: "include",
      signal: AbortSignal.timeout(REFRESH_TIMEOUT_MS),
    });
  } catch {
    getAuthState().clearSession();
    throw new ApiError("unauthorized", 401, "unauthorized");
  }

  if (!response.ok) {
    getAuthState().clearSession();
    throw new ApiError("unauthorized", 401, "unauthorized");
  }

  // KI-071: невалидный refresh — это unauthorized, а не invalid_response:
  // bootstrap не должен показывать пользователю техническую ошибку.
  const parsed = refreshResponseSchema.safeParse(await response.json().catch(() => null));
  if (!parsed.success) {
    getAuthState().clearSession();
    throw new ApiError("unauthorized", 401, "unauthorized");
  }
  const payload = parsed.data;

  // Cookie ротирована backend'ом — JS её не читает и не хранит.
  getAuthState().setSession(payload, payload.user);
  return payload;
}

/** Обновляет access-токен (single-flight); возвращает новую сессию. */
export function refreshSession(): Promise<RefreshResponse> {
  if (!refreshPromise) {
    refreshPromise = performRefresh().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

function isSafeMethod(init?: RequestInit): boolean {
  const method = (init?.method ?? "GET").toUpperCase();
  return method === "GET" || method === "HEAD" || method === "OPTIONS";
}

async function requestRaw(
  path: string,
  init: RequestInit | undefined,
  timeoutMs: number,
): Promise<Response> {
  const token = getAuthState().accessToken;
  let response = await send(path, init, token, timeoutMs);

  if (response.status === 401 && !isNoRefreshPath(path)) {
    const latest = getAuthState().accessToken;
    // Пока запрос летел, другой 401 уже обновил токен — просто повторяем.
    const retryToken =
      latest && latest !== token
        ? latest
        : (await refreshSession()).access_token;
    response = await send(path, init, retryToken, timeoutMs);
  }

  if (!response.ok) {
    return throwForResponse(response);
  }
  return response;
}

function retryPolicy(
  init: RequestInit | undefined,
  options: RequestOptions,
): { attempts: number; baseDelay: number; timeoutMs: number } {
  // POST по умолчанию не повторяем: анализ/комментарий/чат дорогие и
  // неидемпотентны без Idempotency-Key (KI-068). Явный retry — опция вызова.
  return {
    attempts: options.retry ?? (isSafeMethod(init) ? RETRY_ATTEMPTS : 0),
    baseDelay: options.retryBaseMs ?? RETRY_BASE_MS,
    timeoutMs: options.timeoutMs ?? DEFAULT_TIMEOUT_MS,
  };
}

async function withRetry<T>(
  init: RequestInit | undefined,
  options: RequestOptions,
  run: (timeoutMs: number) => Promise<T>,
): Promise<T> {
  const { attempts, baseDelay, timeoutMs } = retryPolicy(init, options);
  for (let attempt = 0; ; attempt += 1) {
    try {
      return await run(timeoutMs);
    } catch (error) {
      if (
        attempt >= attempts ||
        !isRetryable(error) ||
        init?.signal?.aborted
      ) {
        throw error;
      }
      // 429/5xx/сеть: экспоненциальный backoff с небольшим jitter.
      const delay = baseDelay * 2 ** attempt + Math.random() * 100;
      await sleep(delay, init?.signal);
    }
  }
}

/** JSON-ответ с обязательной Zod-схемой (KI-071). */
function requestJson<T>(
  path: string,
  schema: z.ZodType<T>,
  init?: RequestInit,
  options: RequestOptions = {},
): Promise<T> {
  return withRetry(init, options, async (timeoutMs) => {
    const response = await requestRaw(path, init, timeoutMs);
    const text = await response.text();
    if (!text) {
      return invalidResponse(response, new Error("empty body"));
    }
    return parseJson(text, schema, response);
  });
}

/** Ответ без тела (204/200-empty) — например, `change-password`. */
function requestVoid(
  path: string,
  init?: RequestInit,
  options: RequestOptions = {},
): Promise<void> {
  return withRetry(init, options, async (timeoutMs) => {
    await requestRaw(path, init, timeoutMs);
  });
}

/** `POST /auth/register` — создаёт пользователя, токены не выдаёт. */
export function registerUser(
  email: string,
  password: string,
): Promise<RegisterResponse> {
  return requestJson("/auth/register", registerResponseSchema, {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

/** `POST /auth/login` — сохраняет access-токен и профиль в authStore. */
export async function loginUser(
  email: string,
  password: string,
): Promise<LoginResponse> {
  const session = await requestJson("/auth/login", loginResponseSchema, {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  getAuthState().setSession(session, session.user);
  return session;
}

/** `GET /auth/me` — профиль текущего пользователя. */
export function getMe(): Promise<AuthUser> {
  return requestJson("/auth/me", authUserSchema);
}

/**
 * `PATCH /auth/me` — сохранить отображаемое имя и предпочитаемый уровень
 * (T-082). Поля, которых нет в `payload`, backend не меняет; `display_name`
 * обрезается по краям на стороне backend (пустое имя отклоняется 422).
 */
export function updateProfile(payload: {
  display_name?: string;
  level?: Level;
}): Promise<AuthUser> {
  return requestJson("/auth/me", authUserSchema, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

/**
 * `POST /auth/change-password` — сменить пароль под текущей сессией (T-082).
 *
 * Ответ 200 может быть с пустым телом — тело ответа не используется.
 */
export function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  return requestVoid("/auth/change-password", {
    method: "POST",
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  });
}

/**
 * `POST /auth/logout` — backend очищает HttpOnly cookie и отзывает refresh.
 * Сетевую ошибку не пробрасываем: локальный выход важнее, сессию чистим всегда.
 */
export async function logoutUser(): Promise<void> {
  try {
    await fetch(`${API_BASE}/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
  } catch {
    // Backend недоступен — всё равно выходим локально.
  } finally {
    getAuthState().clearSession();
  }
}

/**
 * `POST /auth/logout-all` — глобально отозвать refresh-токены (KI-041).
 *
 * Ответ 204 без тела, поэтому не используем общий `request()` (он парсит
 * JSON). Сетевую/серверную ошибку не пробрасываем: пользователь нажал
 * «выйти», локальная сессия должна исчезнуть в любом случае. Backend мог
 * не отозвать токены (fail-open), но refresh-cookie всё равно очищается.
 */
export async function logoutAllUser(): Promise<void> {
  try {
    const token = getAuthState().accessToken;
    let response = await send("/auth/logout-all", { method: "POST" }, token);
    if (response.status === 401) {
      const latest = getAuthState().accessToken;
      const retryToken =
        latest && latest !== token
          ? latest
          : (await refreshSession()).access_token;
      response = await send(
        "/auth/logout-all",
        { method: "POST" },
        retryToken,
      );
    }
    if (!response.ok) {
      await throwForResponse(response);
    }
  } catch {
    // Локальный выход важнее ответа сервера (как у logoutUser).
  } finally {
    getAuthState().clearSession();
  }
}

/** `GET /auth/verify-email?token=…` — подтвердить email по ссылке из письма. */
export function verifyEmail(token: string): Promise<EmailVerificationResponse> {
  return requestJson(
    `/auth/verify-email?token=${encodeURIComponent(token)}`,
    emailVerificationResponseSchema,
  );
}

/** `POST /auth/forgot-password` — запросить письмо сброса (ответ нейтрален). */
export function forgotPassword(email: string): Promise<MessageResponse> {
  return requestJson("/auth/forgot-password", messageResponseSchema, {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

/** `POST /auth/reset-password` — сменить пароль по токену из письма. */
export function resetPassword(
  token: string,
  newPassword: string,
): Promise<MessageResponse> {
  return requestJson("/auth/reset-password", messageResponseSchema, {
    method: "POST",
    body: JSON.stringify({ token, new_password: newPassword }),
  });
}

export function analyzeGame(pgn: string, level: Level): Promise<AnalyzeResponse> {
  return requestJson("/v1/analyze", analyzeResponseSchema, {
    method: "POST",
    body: JSON.stringify({ pgn, level }),
  });
}

export function getGame(analysisId: string): Promise<AnalyzeResponse> {
  return requestJson(`/v1/games/${analysisId}`, analyzeResponseSchema);
}

export function listGames(limit = 20): Promise<GameListItem[]> {
  return requestJson(`/v1/games?limit=${limit}`, gameListSchema);
}

export function getUsage(): Promise<UsageResponse> {
  return requestJson("/v1/users/me/usage", usageResponseSchema);
}

/**
 * `POST /v1/billing/create-checkout-session` — URL Stripe Checkout (T-083).
 *
 * Тело пустое: success/cancel URL и цену backend знает сам, клиент не может
 * подменить redirect на произвольный внешний адрес.
 */
export function createCheckoutSession(): Promise<BillingSessionResponse> {
  return requestJson(
    "/v1/billing/create-checkout-session",
    billingSessionResponseSchema,
    { method: "POST" },
  );
}

/** `POST /v1/billing/create-portal-session` — URL Stripe Customer Portal. */
export function createPortalSession(): Promise<BillingSessionResponse> {
  return requestJson(
    "/v1/billing/create-portal-session",
    billingSessionResponseSchema,
    { method: "POST" },
  );
}

/** Нормализовать язык i18n (`en-US` → `en`) для LLM-промптов. */
function requestLanguage(language?: string): "ru" | "en" | undefined {
  if (!language) {
    return undefined;
  }
  return language.toLowerCase().startsWith("en") ? "en" : "ru";
}

export function generateCommentary(
  analysisId: string,
  level: Level,
  language?: string,
): Promise<CommentaryResponse> {
  return requestJson("/v1/commentary", commentaryResponseSchema, {
    method: "POST",
    body: JSON.stringify({
      analysis_id: Number(analysisId),
      level,
      language: requestLanguage(language),
    }),
  });
}

export function updateCommentary(
  commentaryId: number,
  text: string,
): Promise<EditedCommentary> {
  return requestJson(`/v1/commentaries/${commentaryId}`, editedCommentarySchema, {
    method: "PATCH",
    body: JSON.stringify({ text }),
  });
}

/**
 * `GET /v1/commentaries/{id}/export/pdf` — PDF-файл комментария (T-107).
 *
 * Запрос защищён JWT, поэтому берём blob вручную (общий `request()`
 * парсит JSON). При 401 — тот же single-flight refresh, что и у JSON-
 * запросов; ошибки сервера превращаются в `ApiError`. `language`
 * нормализуется (`en-US` → `en`) и уходит query-параметром (KI-058);
 * без языка сервер решает по `Accept-Language`.
 */
export async function fetchCommentaryPdf(
  commentaryId: number,
  language?: string,
): Promise<Blob> {
  const lang = requestLanguage(language);
  const query = lang ? `?language=${lang}` : "";
  const path = `/v1/commentaries/${commentaryId}/export/pdf${query}`;
  const token = getAuthState().accessToken;
  let response = await send(path, undefined, token);

  if (response.status === 401) {
    const latest = getAuthState().accessToken;
    const retryToken =
      latest && latest !== token
        ? latest
        : (await refreshSession()).access_token;
    response = await send(path, undefined, retryToken);
  }

  if (!response.ok) {
    return throwForResponse(response);
  }
  return response.blob();
}

/** Скачать PDF комментария в браузере (создаёт временную ссылку). */
export async function downloadCommentaryPdf(
  commentaryId: number,
  language?: string,
): Promise<void> {
  const blob = await fetchCommentaryPdf(commentaryId, language);
  const url = URL.createObjectURL(blob);
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = `commentary-${commentaryId}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    URL.revokeObjectURL(url);
  }
}

/**
 * Тело запроса чата с контекстом выбранного полухода (T-072).
 *
 * `selected_ply` уходит только для реального хода (`ply > 0`): 0 — это
 * стартовая позиция, `null`/`undefined` — контекста нет. Backend трактует
 * отсутствие поля как «без контекста», поэтому для 0 поле не отправляем.
 */
function chatBody(
  body: Record<string, unknown>,
  selectedPly?: number | null,
): Record<string, unknown> {
  if (typeof selectedPly !== "number" || selectedPly <= 0) {
    return body;
  }
  return { ...body, selected_ply: selectedPly };
}

export function askChat(
  analysisId: string,
  level: Level,
  message: string,
  history: ChatHistoryItem[] = [],
  language?: string,
  selectedPly?: number | null,
): Promise<ChatResponse> {
  return requestJson("/v1/chat", chatResponseSchema, {
    method: "POST",
    body: JSON.stringify(
      chatBody(
        {
          analysis_id: Number(analysisId),
          level,
          message,
          history,
          language: requestLanguage(language),
        },
        selectedPly,
      ),
    ),
  });
}

export interface StreamMeta {
  model: string;
  level: string;
  /** T-106: язык сгенерированного комментария. */
  language?: "ru" | "en";
}

export interface StreamDone {
  commentary_id?: number;
  tokens_used: number;
  model?: string;
  validated: boolean;
}

export interface StreamHandlers {
  onDelta: (text: string) => void;
  onMeta?: (meta: StreamMeta) => void;
  signal?: AbortSignal;
}

export async function streamCommentary(
  analysisId: string,
  level: Level,
  handlers: StreamHandlers,
  language?: string,
): Promise<StreamDone> {
  return streamRequest(
    "/v1/commentary/stream",
    {
      analysis_id: Number(analysisId),
      level,
      language: requestLanguage(language),
    },
    handlers,
  );
}

export async function streamChat(
  analysisId: string,
  level: Level,
  message: string,
  handlers: StreamHandlers,
  history: ChatHistoryItem[] = [],
  language?: string,
  selectedPly?: number | null,
): Promise<StreamDone> {
  return streamRequest(
    "/v1/chat/stream",
    chatBody(
      {
        analysis_id: Number(analysisId),
        level,
        message,
        history,
        language: requestLanguage(language),
      },
      selectedPly,
    ),
    handlers,
  );
}

async function streamRequest(
  path: string,
  body: Record<string, unknown>,
  handlers: StreamHandlers,
): Promise<StreamDone> {
  const token = getAuthState().accessToken;

  async function open(accessToken: string | null): Promise<Response> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    };
    if (accessToken) {
      headers.Authorization = `Bearer ${accessToken}`;
    }
    // KI-073: connect-таймаут только до заголовков; после `response.ok`
    // сигнал снимается, иначе он оборвал бы долгую генерацию SSE.
    const connectController = new AbortController();
    const connectTimer = setTimeout(
      () => connectController.abort(),
      STREAM_CONNECT_TIMEOUT_MS,
    );
    try {
      return await fetch(`${API_BASE}${path}`, {
        method: "POST",
        headers,
        body: JSON.stringify(body),
        signal: combineSignals(handlers.signal, connectController.signal),
        // Cookie нужна только для /auth/*; для SSE-запросов она безвредна.
        credentials: "include",
      });
    } catch (cause) {
      if (handlers.signal?.aborted) {
        throw cause;
      }
      if (connectController.signal.aborted) {
        throw new ApiError("Сервер не открыл поток вовремя", 0, "timeout");
      }
      throw new ApiError("Сервер недоступен. Проверьте, запущен ли API.", 0, null);
    } finally {
      clearTimeout(connectTimer);
    }
  }

  let response = await open(token);
  if (response.status === 401) {
    const latest = getAuthState().accessToken;
    const retryToken =
      latest && latest !== token
        ? latest
        : (await refreshSession()).access_token;
    response = await open(retryToken);
  }

  if (!response.ok) {
    return throwForResponse(response);
  }
  if (!response.body) {
    throw new ApiError("Сервер не вернул поток", response.status, null);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let done: StreamDone | null = null;

  while (true) {
    const { value, done: finished } = await readWithTimeout(
      reader,
      STREAM_IDLE_TIMEOUT_MS,
    );
    if (value) {
      buffer += decoder.decode(value, { stream: true });
    }
    buffer = buffer.replace(/\r\n/g, "\n");
    let boundary = buffer.indexOf("\n\n");
    while (boundary >= 0) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const parsed = parseSseBlock(block);
      if (parsed) {
        if (parsed.event === "error") {
          const validated = streamErrorSchema.safeParse(parsed.payload);
          if (!validated.success) {
            invalidResponse(response, validated.error);
          }
          throw new ApiError(
            validated.data.detail ?? "Ошибка стриминга",
            502,
            validated.data.code ?? null,
          );
        }
        if (parsed.event === "meta") {
          const validated = streamMetaSchema.safeParse(parsed.payload);
          if (!validated.success) {
            invalidResponse(response, validated.error);
          }
          handlers.onMeta?.(validated.data);
        } else if (parsed.event === "delta") {
          const validated = streamDeltaSchema.safeParse(parsed.payload);
          if (!validated.success) {
            invalidResponse(response, validated.error);
          }
          if (validated.data.text) {
            handlers.onDelta(validated.data.text);
          }
        } else if (parsed.event === "done") {
          const validated = streamDoneSchema.safeParse(parsed.payload);
          if (!validated.success) {
            invalidResponse(response, validated.error);
          }
          done = validated.data;
        }
      }
      boundary = buffer.indexOf("\n\n");
    }
    if (finished) {
      break;
    }
  }

  if (!done) {
    throw new ApiError("Поток завершился без события done", 502, null);
  }
  return done;
}

export function parseSseBlock(
  block: string,
): { event: string | null; payload: Record<string, unknown> } | null {
  const lines = block.split("\n");
  const dataLines: string[] = [];
  let event: string | null = null;
  for (const line of lines) {
    if (line.startsWith(":")) {
      continue;
    }
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }
  if (!dataLines.length) {
    return null;
  }
  try {
    const payload = JSON.parse(dataLines.join("\n")) as Record<string, unknown>;
    return { event, payload };
  } catch {
    return null;
  }
}
