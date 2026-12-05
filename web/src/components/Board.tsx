import { useEffect, useRef, useState } from "react";
import type {
  KeyboardEvent as ReactKeyboardEvent,
  PointerEvent as ReactPointerEvent,
} from "react";
import { useTranslation } from "react-i18next";
import { defaultPieces } from "react-chessboard";

import type { BoardArrow } from "../lib/arrows";
import { parseFen, uciSquares, type BoardCell } from "../lib/board";

interface BoardProps {
  fen: string;
  lastMove?: string | null;
  /** Разрешено ли перетаскивание фигур (режим интерактивного разбора). */
  interactive?: boolean;
  /**
   * Колбэк перетаскивания фигуры. Возвращает `true`, если ход принят:
   * иначе доска оставляет фигуру на исходной клетке.
   */
  onPieceDrop?: (from: string, to: string) => boolean;
  /**
   * Стрелки поверх доски (T-073): рекомендация и ходы из комментария.
   * Пустой массив/`undefined` — стрелок нет.
   */
  arrows?: BoardArrow[];
}

/** Сторона клетки в системе координат SVG-слоя стрелок. */
const ARROW_GRID = 2048;
const ARROW_CELL = ARROW_GRID / 8;

function squareCenter(square: string): { x: number; y: number } {
  const file = square.charCodeAt(0) - "a".charCodeAt(0);
  const rank = Number(square[1]);
  return {
    x: file * ARROW_CELL + ARROW_CELL / 2,
    y: (8 - rank) * ARROW_CELL + ARROW_CELL / 2,
  };
}

function isSquare(value: string): boolean {
  return /^[a-h][1-8]$/.test(value);
}

/**
 * Слой стрелок в координатах 2048×2048.
 *
 * Формат (один `<svg>` на доску, `path` с `stroke`, маркер с id,
 * оканчивающимся на `f1-b5`) сохранён ради e2e-селекторов
 * `web/e2e/board-arrows.spec.ts`.
 */
function ArrowsLayer({ arrows }: { arrows: BoardArrow[] }) {
  const valid = arrows.filter(
    (arrow) => isSquare(arrow.from) && isSquare(arrow.to),
  );
  if (valid.length === 0) {
    return null;
  }
  return (
    <svg
      className="board__arrows"
      viewBox={`0 0 ${ARROW_GRID} ${ARROW_GRID}`}
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        {valid.map((arrow) => (
          <marker
            key={`marker-${arrow.from}-${arrow.to}`}
            id={`arrow-${arrow.from}-${arrow.to}`}
            markerWidth="4"
            markerHeight="4"
            refX="2.4"
            refY="2"
            orient="auto"
            markerUnits="strokeWidth"
          >
            <polygon points="0 0, 4 2, 0 4" fill={arrow.color} />
          </marker>
        ))}
      </defs>
      {valid.map((arrow) => {
        const from = squareCenter(arrow.from);
        const to = squareCenter(arrow.to);
        const dx = to.x - from.x;
        const dy = to.y - from.y;
        const length = Math.hypot(dx, dy) || 1;
        // Не закрываем фигуры на концах: линия начинается и заканчивается
        // с отступом от центра клетки.
        const startX = from.x + (dx / length) * (ARROW_CELL * 0.28);
        const startY = from.y + (dy / length) * (ARROW_CELL * 0.28);
        const endX = to.x - (dx / length) * (ARROW_CELL * 0.34);
        const endY = to.y - (dy / length) * (ARROW_CELL * 0.34);
        return (
          <path
            key={`${arrow.from}-${arrow.to}`}
            d={`M ${startX} ${startY} L ${endX} ${endY}`}
            stroke={arrow.color}
            strokeWidth={ARROW_CELL * 0.16}
            strokeLinecap="round"
            fill="none"
            opacity={0.82}
            markerEnd={`url(#arrow-${arrow.from}-${arrow.to})`}
          />
        );
      })}
    </svg>
  );
}

/**
 * Доска (KI-075): собственный рендер вместо `react-chessboard`.
 *
 * Библиотека рендерит фигуры как `role="button"` без доступного имени
 * (`aria-command-name` в axe), поэтому каждая клетка получила
 * `aria-label` с координатой и фигурой. DOM-контракт для e2e сохранён:
 * `[data-square]`, `[data-piece]`, `<svg viewBox="0 0 2048 2048">` и
 * pointer-перетаскивание мышью.
 */
export function Board({
  fen,
  lastMove,
  interactive = false,
  onPieceDrop,
  arrows = [],
}: BoardProps) {
  const { t } = useTranslation();
  const rows = parseFen(fen);
  const move = lastMove ? uciSquares(lastMove) : null;
  const [selected, setSelected] = useState<string | null>(null);
  const [dragging, setDragging] = useState<string | null>(null);
  const dragFrom = useRef<string | null>(null);
  const suppressClick = useRef(false);

  // Новая позиция (навигация/сброс варианта) сбрасывает выбор. Активный
  // drag не трогаем: эффект может выполниться уже после pointerdown
  // следующего перетаскивания и оборвать его.
  useEffect(() => {
    setSelected(null);
  }, [fen]);

  const labelFor = (cell: BoardCell): string => {
    if (!cell.code) {
      return t("board.emptySquare", { square: cell.square });
    }
    return t("board.squareLabel", {
      square: cell.square,
      piece: t(`board.pieceNames.${cell.code}`),
    });
  };

  const squareAtPoint = (x: number, y: number): string | null => {
    if (typeof document.elementFromPoint !== "function") {
      return null;
    }
    const element = document.elementFromPoint(x, y);
    const square = element?.closest<HTMLElement>("[data-square]")?.dataset
      .square;
    return square ?? null;
  };

  const tryMove = (from: string, to: string): boolean => {
    if (from === to) {
      return false;
    }
    return onPieceDrop?.(from, to) ?? false;
  };

  const activate = (square: string): void => {
    if (!interactive) {
      return;
    }
    const cell = rows.flat().find((item) => item.square === square);
    if (selected) {
      const accepted = tryMove(selected, square);
      setSelected(accepted ? null : cell?.code ? square : null);
      return;
    }
    if (cell?.code) {
      setSelected(square);
    }
  };

  const handlePointerDown = (
    event: ReactPointerEvent<HTMLElement>,
    square: string,
  ): void => {
    if (!interactive || event.button !== 0) {
      return;
    }
    const cell = rows.flat().find((item) => item.square === square);
    if (!cell?.code) {
      return;
    }
    setDragging(square);
    dragFrom.current = square;
  };

  /**
   * Завершение перетаскивания: `pointerup` слушаем на `window`, потому что
   * курсор может оказаться над любой клеткой (и вне доски). Pointer capture
   * не используем: в Chromium он давал `pointercancel` на повторном drag.
   */
  const finishDrag = (target: string | null): void => {
    const from = dragFrom.current;
    dragFrom.current = null;
    setDragging(null);
    if (!interactive || !from || !target || target === from) {
      suppressClick.current = false;
      return;
    }
    // Клик после drag не должен трактоваться как выбор клетки.
    suppressClick.current = true;
    if (tryMove(from, target)) {
      setSelected(null);
    }
  };

  useEffect(() => {
    if (!dragging) {
      return;
    }
    const handleUp = (event: PointerEvent): void => {
      finishDrag(squareAtPoint(event.clientX, event.clientY));
    };
    const handleCancel = (): void => {
      dragFrom.current = null;
      setDragging(null);
      suppressClick.current = false;
    };
    window.addEventListener("pointerup", handleUp);
    window.addEventListener("pointercancel", handleCancel);
    return () => {
      window.removeEventListener("pointerup", handleUp);
      window.removeEventListener("pointercancel", handleCancel);
    };
    // finishDrag/sqaureAtPoint пересоздаются каждый рендер; для слушателя
    // достаточно актуальной версии на момент начала drag.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dragging]);

  const handleClick = (square: string): void => {
    if (suppressClick.current) {
      suppressClick.current = false;
      return;
    }
    activate(square);
  };

  const handleKeyDown = (
    event: ReactKeyboardEvent<HTMLElement>,
    square: string,
  ): void => {
    if (event.key !== "Enter" && event.key !== " ") {
      return;
    }
    event.preventDefault();
    activate(square);
  };

  return (
    <div className="board-shell">
      <div className="board-frame">
        <div className="board" role="group" aria-label={t("board.label")}>
          {rows.map((row, rowIndex) => (
            <div className="board__row" key={rowIndex}>
              {row.map((cell) => {
                const highlight =
                  move !== null &&
                  (cell.square === move.from || cell.square === move.to);
                const classes = [
                  "board__square",
                  cell.light ? "board__square--light" : "board__square--dark",
                  highlight ? "board__square--last" : "",
                  selected === cell.square ? "board__square--selected" : "",
                  dragging === cell.square ? "board__square--dragging" : "",
                ]
                  .filter(Boolean)
                  .join(" ");
                const piece = cell.code ? defaultPieces[cell.code] : null;
                const PieceSvg = piece;
                const shared = {
                  "data-square": cell.square,
                  "aria-label": labelFor(cell),
                  className: classes,
                  onPointerDown: (event: ReactPointerEvent<HTMLElement>) =>
                    handlePointerDown(event, cell.square),
                  onClick: () => handleClick(cell.square),
                  onKeyDown: (event: ReactKeyboardEvent<HTMLElement>) =>
                    handleKeyDown(event, cell.square),
                };
                const content = (
                  <>
                    {PieceSvg ? (
                      <span className="board__piece" data-piece={cell.code}>
                        <PieceSvg square={cell.square} />
                      </span>
                    ) : null}
                  </>
                );
                return interactive ? (
                  <button type="button" key={cell.square} {...shared}>
                    {content}
                  </button>
                ) : (
                  <div key={cell.square} role="img" {...shared}>
                    {content}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
        <div className="board__coords" aria-hidden="true">
          {Array.from("abcdefgh").map((file, index) => (
            <span
              key={`file-${file}`}
              className="board__coord board__coord--file"
              style={{ left: `${((index + 0.5) / 8) * 100}%` }}
            >
              {file}
            </span>
          ))}
          {Array.from("87654321").map((rank, index) => (
            <span
              key={`rank-${rank}`}
              className="board__coord board__coord--rank"
              style={{ top: `${((index + 0.5) / 8) * 100}%` }}
            >
              {rank}
            </span>
          ))}
        </div>
        <ArrowsLayer arrows={arrows} />
      </div>
    </div>
  );
}
