/** KI-071: невалидный JSON/схема превращаются в ApiError, а не в SyntaxError. */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const ANALYSIS = {
  analysis_id: "1",
  status: "completed",
  meta: { white: null, black: null, eco: null },
  initial_fen: "fen",
  moves_analyzed: 0,
  time_taken_ms: 1,
  summary: { blunders: 0, mistakes: 0, inaccuracies: 0 },
  moves: [],
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  vi.resetModules();
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api: response validation (KI-071)", () => {
  it("битый JSON → ApiError invalid_response", async () => {
    const { getUsage, ApiError } = await import("./api");
    fetchMock.mockResolvedValueOnce(new Response("not-json"));
    const error = await getUsage().catch((cause: unknown) => cause);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ code: "invalid_response" });
  });

  it("валидный JSON с неверной схемой → ApiError invalid_response", async () => {
    const { getUsage } = await import("./api");
    fetchMock.mockResolvedValueOnce(jsonResponse({ tier: "free" }));
    await expect(getUsage()).rejects.toMatchObject({
      code: "invalid_response",
    });
  });

  it("сохраняет новые поля бэкенда (engine_wall_time_ms)", async () => {
    const { analyzeGame } = await import("./api");
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        ...ANALYSIS,
        engine_wall_time_ms: 42,
        deadline_ms: 30_000,
        budget_exceeded: false,
      }),
    );
    const result = await analyzeGame("1. e4", "club");
    expect(result).toHaveProperty("engine_wall_time_ms", 42);
  });

  it("change-password с пустым телом не падает", async () => {
    const { changePassword } = await import("./api");
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await expect(
      changePassword("old-password", "new-password"),
    ).resolves.toBeUndefined();
  });

  it("login с невалидным user не устанавливает сессию", async () => {
    const { loginUser } = await import("./api");
    const { useAuthStore } = await import("./stores/authStore");
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        access_token: "token",
        token_type: "bearer",
        expires_in: 900,
        user: { id: "not-a-number" },
      }),
    );
    await expect(loginUser("a@b.c", "password")).rejects.toMatchObject({
      code: "invalid_response",
    });
    expect(useAuthStore.getState().accessToken).toBeNull();
  });
});
