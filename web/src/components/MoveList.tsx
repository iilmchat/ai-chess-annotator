import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";

import { classificationLabel, formatEval, movePrefix } from "../lib/format";
import type { AnalyzedMove } from "../types";

interface MoveListProps {
  moves: AnalyzedMove[];
  selectedPly: number;
  onSelect: (ply: number) => void;
}

export function MoveList({ moves, selectedPly, onSelect }: MoveListProps) {
  const { t } = useTranslation();
  const [showEvals, setShowEvals] = useState(true);
  const gridRef = useRef<HTMLDivElement | null>(null);

  const allPlies = [0, ...moves.map((move) => move.ply)];

  // KI-072: активный ход всегда виден при навигации стрелками/Home/End.
  useEffect(() => {
    gridRef.current
      ?.querySelector<HTMLElement>(`#move-${selectedPly}`)
      ?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [selectedPly]);

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const current = allPlies.indexOf(selectedPly);
    const index = current < 0 ? 0 : current;
    let next: number | null = null;
    switch (event.key) {
      case "ArrowRight":
      case "ArrowDown":
        next = allPlies[Math.min(allPlies.length - 1, index + 1)];
        break;
      case "ArrowLeft":
      case "ArrowUp":
        next = allPlies[Math.max(0, index - 1)];
        break;
      case "Home":
        next = allPlies[0];
        break;
      case "End":
        next = allPlies[allPlies.length - 1];
        break;
      default:
        return;
    }
    if (next === null) {
      return;
    }
    event.preventDefault();
    onSelect(next);
    window.requestAnimationFrame(() => {
      gridRef.current
        ?.querySelector<HTMLElement>(`#move-${next}`)
        ?.focus();
    });
  }

  return (
    <section className="moves" aria-label={t("moves.title")}>
      <div className="moves__header">
        <h2>{t("moves.title")}</h2>
        <div className="moves__header-right">
          <span className="muted">{t("moves.count", { count: moves.length })}</span>
          <label className="moves__toggle">
            <input
              type="checkbox"
              data-testid="toggle-evals"
              checked={showEvals}
              onChange={(event) => setShowEvals(event.target.checked)}
            />
            <span>{t("moves.toggleEvals")}</span>
          </label>
        </div>
      </div>
      <div
        className="moves__grid"
        ref={gridRef}
        role="toolbar"
        aria-orientation="vertical"
        aria-label={t("moves.title")}
        onKeyDown={handleKeyDown}
      >
        <button
          type="button"
          id="move-0"
          className={`move move--start ${selectedPly === 0 ? "move--active" : ""}`}
          tabIndex={selectedPly === 0 ? 0 : -1}
          aria-current={selectedPly === 0 ? "true" : undefined}
          onClick={() => onSelect(0)}
        >
          {t("moves.start")}
        </button>
        {moves.map((move) => {
          const label = t(`class.${move.classification}`, {
            defaultValue: classificationLabel(move.classification),
          });
          const active = selectedPly === move.ply;
          return (
            <button
              key={move.ply}
              type="button"
              id={`move-${move.ply}`}
              className={`move move--${move.classification} ${
                active ? "move--active" : ""
              }`}
              tabIndex={active ? 0 : -1}
              aria-current={active ? "true" : undefined}
              onClick={() => onSelect(move.ply)}
              title={
                showEvals
                  ? `${move.san}: ${label}, ${move.delta_cp} cp`
                  : `${move.san}: ${label}`
              }
            >
              <span className="move__prefix">{movePrefix(move.ply)}</span>
              <span className="move__san">{move.san}</span>
              {showEvals ? (
                <span className="move__eval">
                  {formatEval(move.eval_cp, move.mate)}
                </span>
              ) : null}
            </button>
          );
        })}
      </div>
    </section>
  );
}
