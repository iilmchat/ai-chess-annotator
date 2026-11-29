/** KI-074: главная страница — PGN, уровень, разбор и загрузка файла. */

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes, useParams } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { analyzeGame, ApiError } from "../api";
import { DEMO_PGN } from "../lib/pgn";
import { useAnalysisStore } from "../stores/analysisStore";
import type { AnalyzeResponse } from "../types";
import HomePage from "./HomePage";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, analyzeGame: vi.fn() };
});

// Тяжёлый workspace (доска/recharts) не нужен: страница отвечает за панель PGN.
vi.mock("../components/AnalysisWorkspace", () => ({
  AnalysisWorkspace: ({ leftPanel }: { leftPanel?: ReactNode }) => (
    <div data-testid="workspace">{leftPanel}</div>
  ),
}));

const ANALYSIS: AnalyzeResponse = {
  analysis_id: "42",
  status: "completed",
  meta: { white: "A", black: "B", eco: "C20" },
  initial_fen: "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  analysis_level: "club",
  moves_analyzed: 2,
  time_taken_ms: 1200,
  summary: { blunders: 0, mistakes: 0, inaccuracies: 0 },
  moves: [],
};

function AnalysisRoute() {
  const { id } = useParams<{ id: string }>();
  return <div>analysis-route:{id}</div>;
}

function renderHome() {
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/analysis/:id" element={<AnalysisRoute />} />
      </Routes>
    </MemoryRouter>,
  );
}

function resetAnalysisStore() {
  useAnalysisStore.setState({
    pgn: "",
    level: "club",
    analysis: null,
    positions: [],
    initialFen: "",
    selectedPly: 0,
    commentaryText: null,
  });
}

beforeEach(() => {
  resetAnalysisStore();
});

describe("HomePage", () => {
  it("рендерит редактор PGN и кнопку разбора", () => {
    renderHome();
    expect(screen.getByLabelText("Вставьте PGN партии")).toHaveValue("");
    expect(
      screen.getByRole("button", { name: "Разобрать партию" }),
    ).toBeEnabled();
    expect(screen.getByRole("button", { name: "Пример" })).toBeEnabled();
  });

  it("пустой PGN не отправляет запрос и показывает ошибку", async () => {
    renderHome();
    await userEvent.click(screen.getByRole("button", { name: "Разобрать партию" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Вставьте PGN партии.");
    expect(analyzeGame).not.toHaveBeenCalled();
  });

  it("разбирает валидный PGN и переходит на страницу анализа", async () => {
    vi.mocked(analyzeGame).mockResolvedValue(ANALYSIS);
    renderHome();
    const textarea = screen.getByLabelText("Вставьте PGN партии");
    await userEvent.type(textarea, "1. e4 e5");
    await userEvent.click(screen.getByRole("button", { name: "Разобрать партию" }));

    expect(analyzeGame).toHaveBeenCalledWith("1. e4 e5", "club");
    expect(await screen.findByText("analysis-route:42")).toBeInTheDocument();
    expect(useAnalysisStore.getState().analysis?.analysis_id).toBe("42");
  });

  it("показывает ошибку невалидного PGN без запроса к API", async () => {
    renderHome();
    await userEvent.type(
      screen.getByLabelText("Вставьте PGN партии"),
      "1. e4 e5 2. Qxe5",
    );
    await userEvent.click(screen.getByRole("button", { name: "Разобрать партию" }));
    expect(screen.getByRole("alert")).toHaveTextContent("PGN:");
    expect(analyzeGame).not.toHaveBeenCalled();
  });

  it("показывает текст сетевой ошибки", async () => {
    vi.mocked(analyzeGame).mockRejectedValue(new Error("boom"));
    renderHome();
    await userEvent.type(screen.getByLabelText("Вставьте PGN партии"), "1. e4 e5");
    await userEvent.click(screen.getByRole("button", { name: "Разобрать партию" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("boom");
  });

  it("403 email_not_verified объясняет необходимость подтверждения", async () => {
    vi.mocked(analyzeGame).mockRejectedValue(
      new ApiError("email not verified", 403, "email_not_verified"),
    );
    renderHome();
    await userEvent.type(screen.getByLabelText("Вставьте PGN партии"), "1. e4 e5");
    await userEvent.click(screen.getByRole("button", { name: "Разобрать партию" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Подтвердите email, чтобы открыть анализ партий",
    );
  });

  it("меняет уровень анализа в селекте", async () => {
    renderHome();
    await userEvent.selectOptions(
      screen.getByRole("combobox"),
      "gm",
    );
    expect(useAnalysisStore.getState().level).toBe("gm");
  });

  it("кнопка «Пример» подставляет демо-PGN", async () => {
    renderHome();
    await userEvent.click(screen.getByRole("button", { name: "Пример" }));
    expect(screen.getByLabelText("Вставьте PGN партии")).toHaveValue(DEMO_PGN);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("загружает PGN из .pgn-файла", async () => {
    renderHome();
    const input = screen.getByTestId("pgn-file-input");
    const file = new File(["1. e4 e5"], "game.pgn", { type: "text/plain" });
    fireEvent.change(input, { target: { files: [file] } });
    await waitFor(() =>
      expect(screen.getByLabelText("Вставьте PGN партии")).toHaveValue(
        "1. e4 e5",
      ),
    );
  });

  it("отклоняет файл с неправильным расширением", async () => {
    renderHome();
    const input = screen.getByTestId("pgn-file-input");
    const file = new File(["1. e4 e5"], "game.txt", { type: "text/plain" });
    fireEvent.change(input, { target: { files: [file] } });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Нужен файл с расширением .pgn.",
    );
  });

  it("отклоняет пустой .pgn-файл", async () => {
    renderHome();
    const input = screen.getByTestId("pgn-file-input");
    const file = new File([], "empty.pgn", { type: "text/plain" });
    fireEvent.change(input, { target: { files: [file] } });
    expect(await screen.findByRole("alert")).toHaveTextContent("Файл пустой.");
  });

  it("без выбранного файла ничего не делает", () => {
    renderHome();
    const input = screen.getByTestId("pgn-file-input");
    fireEvent.change(input, { target: { files: [] } });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByLabelText("Вставьте PGN партии")).toHaveValue("");
  });
});
