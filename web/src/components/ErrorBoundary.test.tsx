/** KI-074: ErrorBoundary — fallback вместо упавшего поддерева. */

import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ErrorBoundary } from "./ErrorBoundary";

function Boom(): never {
  throw new Error("render crashed");
}

beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

describe("ErrorBoundary", () => {
  it("рендерит детей, пока ошибки нет", () => {
    render(
      <ErrorBoundary>
        <div>safe-content</div>
      </ErrorBoundary>,
    );
    expect(screen.getByText("safe-content")).toBeInTheDocument();
  });

  it("показывает fallback с текстом ошибки", () => {
    render(
      <ErrorBoundary>
        <Boom />
      </ErrorBoundary>,
    );
    expect(
      screen.getByRole("heading", { name: "Что-то сломалось" }),
    ).toBeInTheDocument();
    expect(screen.getByText("render crashed")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Перезагрузить" }),
    ).toBeInTheDocument();
    expect(console.error).toHaveBeenCalled();
  });
});
