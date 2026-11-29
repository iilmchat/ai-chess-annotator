/** KI-074: страница анализа — загрузка, ошибка, кэш и успешный рендер. */

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { getGame } from "../api";
import { useAnalysisStore } from "../stores/analysisStore";
import type { AnalyzeResponse } from "../types";
import AnalysisPage from "./AnalysisPage";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, getGame: vi.fn() };
});

vi.mock("../components/AnalysisWorkspace", () => ({
  AnalysisWorkspace: ({ leftPanel }: { leftPanel?: ReactNode }) => (
    <div data-testid="workspace">{leftPanel}</div>
  ),
}));

const GAME: AnalyzeResponse = {
  analysis_id: "7",
  status: "completed",
  meta: { white: "Смыслов", black: "Фишер", eco: "D98" },
  initial_fen: "start-fen",
  analysis_level: "gm",
  moves_analyzed: 2,
  time_taken_ms: 1500,
  created_at: "2026-02-01T12:00:00Z",
  summary: { blunders: 0, mistakes: 1, inaccuracies: 2 },
  moves: [
    {
      ply: 1,
      san: "e4",
      uci: "e2e4",
      fen: "fen-1",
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

function renderAnalysis(path = "/analysis/7") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/analysis/:id" element={<AnalysisPage />} />
        <Route path="/analysis" element={<AnalysisPage />} />
        <Route path="/history" element={<div>history-route</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  useAnalysisStore.setState({
    pgn: "",
    level: "club",
    analysis: null,
    positions: [],
    initialFen: "",
    selectedPly: 0,
    commentaryText: null,
  });
});

describe("AnalysisPage", () => {
  it("показывает skeleton, пока партия загружается", () => {
    vi.mocked(getGame).mockReturnValue(new Promise<AnalyzeResponse>(() => undefined));
    renderAnalysis();
    expect(screen.getByLabelText("Loading analysis")).toHaveAttribute(
      "aria-busy",
      "true",
    );
  });

  it("загружает партию и рендерит workspace с информацией", async () => {
    vi.mocked(getGame).mockResolvedValue(GAME);
    renderAnalysis();

    expect(await screen.findByTestId("workspace")).toBeInTheDocument();
    expect(getGame).toHaveBeenCalledWith("7");
    expect(screen.getByText("Смыслов — Фишер")).toBeInTheDocument();
    expect(screen.getByText(/Уровень: Гроссмейстер/)).toBeInTheDocument();

    const state = useAnalysisStore.getState();
    expect(state.analysis?.analysis_id).toBe("7");
    expect(state.level).toBe("gm");
    expect(state.positions).toHaveLength(1);
    expect(state.positions[0]).toMatchObject({ ply: 1, san: "e4", uci: "e2e4" });
    expect(state.initialFen).toBe("start-fen");
  });

  it("не повторяет запрос, если разбор уже в store", () => {
    useAnalysisStore.setState({
      analysis: GAME,
      positions: [{ ply: 1, san: "e4", uci: "e2e4", fen: "fen-1" }],
      initialFen: "start-fen",
      selectedPly: 1,
      level: "gm",
    });
    renderAnalysis();

    expect(screen.getByTestId("workspace")).toBeInTheDocument();
    expect(getGame).not.toHaveBeenCalled();
  });

  it("показывает ошибку загрузки и возвращает к истории", async () => {
    vi.mocked(getGame).mockRejectedValue(new Error("game failed"));
    renderAnalysis();

    expect(await screen.findByRole("alert")).toHaveTextContent("game failed");
    await userEvent.click(screen.getByRole("button", { name: "К истории" }));
    expect(screen.getByText("history-route")).toBeInTheDocument();
  });

  it("без ID показывает ошибку об отсутствии партии", async () => {
    renderAnalysis("/analysis");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Не указан ID партии.",
    );
    expect(getGame).not.toHaveBeenCalled();
  });

  it("подставляет клубный уровень, если analysis_level не задан", async () => {
    vi.mocked(getGame).mockResolvedValue({
      ...GAME,
      analysis_level: undefined,
      created_at: undefined,
    });
    renderAnalysis();

    await screen.findByTestId("workspace");
    expect(useAnalysisStore.getState().level).toBe("club");
  });
});
