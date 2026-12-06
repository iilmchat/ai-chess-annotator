/**
 * Runtime-схемы ответов API (KI-071).
 *
 * `z.looseObject` (а не `z.object`): бэкенд может добавить поле раньше, чем
 * обновится `types.ts`, и лишние ключи не должны ломать клиент/теряться.
 * Обязательность полей повторяет `types.ts`; опциональные — строго как там.
 */
import { z } from "zod";

export const levelSchema = z.enum(["beginner", "club", "gm"]);
export const userRoleSchema = z.enum(["user", "admin", "auditor"]);
export const userTierSchema = z.enum(["free", "pro"]);

export const authUserSchema = z.looseObject({
  id: z.number().int(),
  email: z.string().min(1),
  level: levelSchema,
  role: userRoleSchema,
  tier: userTierSchema,
  is_active: z.boolean(),
  is_verified: z.boolean(),
  display_name: z.string().nullable().optional(),
  created_at: z.string(),
});

export const authTokensSchema = z.looseObject({
  access_token: z.string().min(1),
  token_type: z.string(),
  expires_in: z.number().int().nonnegative(),
});

export const loginResponseSchema = z.looseObject({
  ...authTokensSchema.shape,
  user: authUserSchema,
});

export const refreshResponseSchema = loginResponseSchema;
export const registerResponseSchema = authUserSchema;

export const emailVerificationResponseSchema = z.looseObject({
  email: z.string().min(1),
  is_verified: z.boolean(),
});

export const messageResponseSchema = z.looseObject({
  detail: z.string(),
});

export const billingSessionResponseSchema = z.looseObject({
  url: z.string().min(1),
});

export const usageResponseSchema = z.looseObject({
  tier: userTierSchema,
  used_tokens: z.number().int().nonnegative(),
  limit_tokens: z.number().int().nonnegative(),
  remaining_tokens: z.number().int().nonnegative(),
  reset_at: z.number().int(),
  enabled: z.boolean(),
});

export const motifSchema = z.looseObject({
  type: z.string(),
  description: z.string(),
  importance: z.number(),
});

export const recommendedMoveSchema = z.looseObject({
  san: z.string(),
  uci: z.string(),
  eval_cp: z.number().int().nullable(),
  mate: z.number().int().nullable(),
});

export const analyzedMoveSchema = z.looseObject({
  ply: z.number().int().min(1),
  san: z.string(),
  uci: z.string(),
  fen: z.string(),
  eval_cp: z.number().int().nullable(),
  mate: z.number().int().nullable(),
  best_move_san: z.string(),
  delta_cp: z.number().int().nonnegative(),
  classification: z.string(),
  motifs: z.array(motifSchema),
  recommended_move: recommendedMoveSchema.nullable(),
});

export const gameCommentarySchema = z.looseObject({
  id: z.number().int(),
  level: levelSchema,
  text: z.string(),
  model: z.string(),
  tokens_in: z.number().int().nonnegative(),
  tokens_out: z.number().int().nonnegative(),
  validated: z.boolean(),
  human_edited: z.boolean(),
  created_at: z.string(),
});

export const analyzeResponseSchema = z.looseObject({
  analysis_id: z.string().min(1),
  status: z.literal("completed"),
  meta: z.looseObject({
    white: z.string().nullable(),
    black: z.string().nullable(),
    eco: z.string().nullable(),
  }),
  initial_fen: z.string(),
  analysis_level: levelSchema.optional(),
  moves_analyzed: z.number().int().nonnegative(),
  time_taken_ms: z.number().int().nonnegative(),
  summary: z.looseObject({
    blunders: z.number().int().nonnegative(),
    mistakes: z.number().int().nonnegative(),
    inaccuracies: z.number().int().nonnegative(),
  }),
  moves: z.array(analyzedMoveSchema),
  commentaries: z.array(gameCommentarySchema).optional(),
  created_at: z.string().optional(),
  // T-137: поля есть в новом бэкенде, но не в старых e2e-фикстурах.
  engine_wall_time_ms: z.number().int().nonnegative().optional(),
  deadline_ms: z.number().int().nonnegative().optional(),
  budget_exceeded: z.boolean().optional(),
});

export const gameListItemSchema = z.looseObject({
  id: z.string().min(1),
  white: z.string().nullable(),
  black: z.string().nullable(),
  event: z.string().nullable(),
  level: levelSchema,
  created_at: z.string(),
});

export const gameListSchema = z.array(gameListItemSchema);

export const commentaryResponseSchema = z.looseObject({
  commentary_id: z.number().int(),
  text: z.string(),
  tokens_used: z.number().int().nonnegative(),
  validated: z.boolean(),
  model: z.string(),
  attempts: z.number().int().min(1),
});

export const editedCommentarySchema = z.looseObject({
  commentary_id: z.number().int(),
  game_id: z.number().int(),
  level: levelSchema,
  text: z.string(),
  edit_id: z.number().int(),
  model: z.string(),
  validated: z.boolean(),
  human_edited: z.boolean(),
  created_at: z.string(),
});

export const chatHistoryItemSchema = z.looseObject({
  role: z.enum(["user", "assistant"]),
  content: z.string(),
});

export const chatResponseSchema = z.looseObject({
  reply: z.string(),
  tokens_used: z.number().int().nonnegative(),
});

export const streamMetaSchema = z.looseObject({
  model: z.string(),
  level: z.string(),
  language: z.enum(["ru", "en"]).optional(),
  selected_ply: z.number().int().optional(),
});

export const streamDeltaSchema = z.looseObject({
  text: z.string(),
});

export const streamDoneSchema = z.looseObject({
  commentary_id: z.number().int().optional(),
  tokens_used: z.number().int().nonnegative(),
  model: z.string().optional(),
  validated: z.boolean(),
});

export const streamErrorSchema = z.looseObject({
  code: z.string().optional(),
  detail: z.string().optional(),
  illegal: z.array(z.string()).optional(),
});

export type LevelSchema = z.infer<typeof levelSchema>;
