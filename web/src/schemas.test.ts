/** KI-071: Zod-схемы ответов — валидные кейсы и обратная совместимость. */

import { describe, expect, it } from "vitest";

import {
  analyzeResponseSchema,
  authUserSchema,
  editedCommentarySchema,
  gameListSchema,
  loginResponseSchema,
  streamDoneSchema,
  streamMetaSchema,
  usageResponseSchema,
} from "./schemas";

const USER = {
  id: 1,
  email: "user@example.com",
  level: "club",
  role: "user",
  tier: "free",
  is_active: true,
  is_verified: true,
  created_at: "2026-01-01T00:00:00Z",
};

const USAGE = {
  tier: "free",
  used_tokens: 10,
  limit_tokens: 50_000,
  remaining_tokens: 49_990,
  reset_at: 0,
  enabled: true,
};

const ANALYSIS = {
  analysis_id: "1",
  status: "completed",
  meta: { white: "A", black: "B", eco: "C20" },
  initial_fen: "start",
  moves_analyzed: 1,
  time_taken_ms: 10,
  summary: { blunders: 0, mistakes: 0, inaccuracies: 0 },
  moves: [
    {
      ply: 1,
      san: "e4",
      uci: "e2e4",
      fen: "fen",
      eval_cp: 20,
      mate: null,
      best_move_san: "e4",
      delta_cp: 0,
      classification: "good",
      motifs: [],
      recommended_move: null,
    },
  ],
};

describe("schemas: valid payloads", () => {
  it("auth + login + usage", () => {
    expect(authUserSchema.parse(USER).email).toBe(USER.email);
    expect(
      loginResponseSchema.parse({
        access_token: "token",
        token_type: "bearer",
        expires_in: 900,
        user: USER,
      }).user.id,
    ).toBe(1);
    expect(usageResponseSchema.parse(USAGE).remaining_tokens).toBe(49_990);
  });

  it("analyze response and game list", () => {
    expect(analyzeResponseSchema.parse(ANALYSIS).moves[0].san).toBe("e4");
    expect(
      gameListSchema.parse([
        {
          id: "1",
          white: null,
          black: null,
          event: null,
          level: "club",
          created_at: "2026-01-01T00:00:00Z",
        },
      ])[0].level,
    ).toBe("club");
  });

  it("edited commentary", () => {
    const parsed = editedCommentarySchema.parse({
      commentary_id: 1,
      game_id: 2,
      level: "club",
      text: "text",
      edit_id: 3,
      model: "m",
      validated: true,
      human_edited: true,
      created_at: "2026-01-01T00:00:00Z",
    });
    expect(parsed.edit_id).toBe(3);
  });
});

describe("schemas: invalid payloads", () => {
  it("rejects missing required field", () => {
    expect(() =>
      usageResponseSchema.parse({ tier: "free", used_tokens: 1 }),
    ).toThrow();
  });

  it("rejects wrong type and enum", () => {
    expect(() =>
      analyzeResponseSchema.parse({
        ...ANALYSIS,
        moves: [{ ...ANALYSIS.moves[0], ply: "1" }],
      }),
    ).toThrow();
    expect(() => authUserSchema.parse({ ...USER, level: "master" })).toThrow();
  });
});

describe("schemas: forward compatibility", () => {
  it("keeps unknown fields (z.looseObject)", () => {
    const parsed = analyzeResponseSchema.parse({
      ...ANALYSIS,
      engine_wall_time_ms: 123,
      deadline_ms: 30_000,
      budget_exceeded: false,
    });
    expect(parsed).toHaveProperty("engine_wall_time_ms", 123);
  });

  it("allows optional fields absent in old fixtures", () => {
    expect(streamMetaSchema.parse({ model: "m", level: "club" })).toBeTruthy();
    expect(streamDoneSchema.parse({ tokens_used: 1, validated: true })).toBeTruthy();
    // В старых фикстурах `display_name` отсутствует — поле опционально.
    expect(authUserSchema.parse(USER).id).toBe(1);
  });
});
