import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Board } from "./Board";
import { START_FEN } from "../lib/format";

describe("Board accessibility (KI-075)", () => {
  it("у каждой клетки есть доступное имя с фигурой", () => {
    render(<Board fen={START_FEN} />);

    expect(screen.getByRole("group", { name: "Шахматная доска" })).toBeVisible();
    expect(screen.getByRole("img", { name: "e2 — белая пешка" })).toBeVisible();
    expect(screen.getByRole("img", { name: "a8 — чёрная ладья" })).toBeVisible();
    expect(screen.getByRole("img", { name: "e4 — пусто" })).toBeVisible();
    expect(screen.getAllByRole("img")).toHaveLength(64);
  });

  it("сохраняет DOM-контракт e2e: data-square и data-piece", () => {
    const { container } = render(<Board fen={START_FEN} />);

    expect(
      container.querySelector('[data-square="e2"] [data-piece="wP"]'),
    ).not.toBeNull();
    expect(
      container.querySelector('[data-square="a8"] [data-piece="bR"]'),
    ).not.toBeNull();
  });

  it("подсвечивает клетки последнего хода", () => {
    const { container } = render(
      <Board fen={START_FEN} lastMove="e2e4" />,
    );

    expect(container.querySelector('[data-square="e2"]')).toHaveClass(
      "board__square--last",
    );
    expect(container.querySelector('[data-square="e4"]')).toHaveClass(
      "board__square--last",
    );
  });
});

describe("Board arrows (T-073)", () => {
  it("рисует стрелки в SVG-слое с маркерами, которые ждёт e2e", () => {
    const { container } = render(
      <Board
        fen={START_FEN}
        arrows={[
          { from: "f1", to: "b5", color: "green" },
          { from: "a1", to: "a5", color: "red" },
        ]}
      />,
    );

    const layer = container.querySelector('svg[viewBox="0 0 2048 2048"]');
    expect(layer).not.toBeNull();
    expect(layer?.querySelectorAll("path")).toHaveLength(2);
    expect(
      layer?.querySelector('marker[id$="f1-b5"] polygon'),
    ).toHaveAttribute("fill", "green");
    expect(
      layer?.querySelector('marker[id$="a1-a5"] polygon'),
    ).toHaveAttribute("fill", "red");
  });

  it("пропускает некорректные координаты", () => {
    const { container } = render(
      <Board fen={START_FEN} arrows={[{ from: "z9", to: "b5", color: "green" }]} />,
    );

    expect(container.querySelector('svg[viewBox="0 0 2048 2048"]')).toBeNull();
  });
});

describe("Board interaction", () => {
  it("ходит кликом: выбор фигуры, затем целевая клетка", () => {
    const onPieceDrop = vi.fn(() => true);
    render(<Board fen={START_FEN} interactive onPieceDrop={onPieceDrop} />);

    fireEvent.click(screen.getByRole("button", { name: "e2 — белая пешка" }));
    fireEvent.click(screen.getByRole("button", { name: "e4 — пусто" }));

    expect(onPieceDrop).toHaveBeenCalledWith("e2", "e4");
  });

  it("поддерживает клавиатуру: Enter выбирает фигуру и делает ход", () => {
    const onPieceDrop = vi.fn(() => true);
    render(<Board fen={START_FEN} interactive onPieceDrop={onPieceDrop} />);

    const from = screen.getByRole("button", { name: "g1 — белый конь" });
    const to = screen.getByRole("button", { name: "f3 — пусто" });
    fireEvent.keyDown(from, { key: "Enter" });
    fireEvent.keyDown(to, { key: "Enter" });

    expect(onPieceDrop).toHaveBeenCalledWith("g1", "f3");
  });

  it("не двигает клетку на себя", () => {
    const onPieceDrop = vi.fn(() => true);
    render(<Board fen={START_FEN} interactive onPieceDrop={onPieceDrop} />);

    const square = screen.getByRole("button", { name: "e2 — белая пешка" });
    fireEvent.click(square);
    fireEvent.click(square);

    expect(onPieceDrop).not.toHaveBeenCalled();
  });

  it("в просмотровом режиме клетки не интерактивны", () => {
    render(<Board fen={START_FEN} />);

    expect(screen.queryByRole("button")).toBeNull();
  });
});
