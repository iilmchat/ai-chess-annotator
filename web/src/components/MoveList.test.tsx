/** KI-072: roving tabindex и стрелки в списке ходов. */

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { AnalyzedMove } from "../types";
import { MoveList } from "./MoveList";

function move(ply: number, san: string): AnalyzedMove {
  return {
    ply,
    san,
    uci: "e2e4",
    fen: "fen",
    eval_cp: 20,
    mate: null,
    best_move_san: san,
    delta_cp: 0,
    classification: "good",
    motifs: [],
    recommended_move: null,
  };
}

const MOVES = [move(1, "e4"), move(2, "e5"), move(3, "Nf3")];

describe("MoveList keyboard (KI-072)", () => {
  it("ровно один элемент в tab-порядке и aria-current на активном", () => {
    render(<MoveList moves={MOVES} selectedPly={2} onSelect={vi.fn()} />);
    const buttons = screen.getAllByRole("button", { name: /e4|e5|Nf3|Начало/ });
    const tabbable = buttons.filter((button) => button.getAttribute("tabindex") === "0");
    expect(tabbable).toHaveLength(1);
    expect(tabbable[0]).toHaveAttribute("aria-current", "true");
    expect(tabbable[0]).toHaveAttribute("id", "move-2");
  });

  it("ArrowRight/Left/Home/End двигают выбор", () => {
    const onSelect = vi.fn();
    render(<MoveList moves={MOVES} selectedPly={1} onSelect={onSelect} />);
    const toolbar = screen.getByRole("toolbar");
    fireEvent.keyDown(toolbar, { key: "ArrowRight" });
    expect(onSelect).toHaveBeenLastCalledWith(2);
    fireEvent.keyDown(toolbar, { key: "End" });
    expect(onSelect).toHaveBeenLastCalledWith(3);
    fireEvent.keyDown(toolbar, { key: "Home" });
    expect(onSelect).toHaveBeenLastCalledWith(0);
    fireEvent.keyDown(toolbar, { key: "ArrowLeft" });
    expect(onSelect).toHaveBeenLastCalledWith(0);
  });
});
