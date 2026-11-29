/** KI-073: таймауты и retry/backoff на границе API. */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const USAGE = {
  tier: "free",
  used_tokens: 10,
  limit_tokens: 50_000,
  remaining_tokens: 49_990,
  reset_at: 0,
  enabled: true,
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

describe("api: retry (KI-073)", () => {
  it("повторяет GET при 503 и возвращает успешный ответ", async () => {
    const { getUsage } = await import("./api");
    fetchMock
      .mockResolvedValueOnce(jsonResponse({ detail: "down" }, 503))
      .mockResolvedValueOnce(jsonResponse({ detail: "down" }, 503))
      .mockResolvedValueOnce(jsonResponse(USAGE));

    await expect(getUsage()).resolves.toMatchObject({ tier: "free" });
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("не повторяет POST /v1/analyze без явной опции", async () => {
    const { analyzeGame, ApiError } = await import("./api");
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "down" }, 503));

    await expect(analyzeGame("1. e4", "club")).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("не повторяет 422", async () => {
    const { getUsage } = await import("./api");
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "bad" }, 422));

    await expect(getUsage()).rejects.toMatchObject({ status: 422 });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("превращает TimeoutError в ApiError code=timeout", async () => {
    const { getUsage, ApiError } = await import("./api");
    fetchMock.mockRejectedValue(
      new DOMException("Timed out", "TimeoutError"),
    );

    const error = await getUsage().catch((cause: unknown) => cause);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 0, code: "timeout" });
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });
});
