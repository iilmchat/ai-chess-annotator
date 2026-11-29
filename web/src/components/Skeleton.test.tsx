/** KI-074: skeleton'ы — базовый и экран загрузки разбора. */

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AnalysisSkeleton, Skeleton } from "./Skeleton";

describe("Skeleton", () => {
  it("рендерит заданное число строк с aria-label загрузки", () => {
    const { container } = render(<Skeleton lines={2} />);
    expect(screen.getByRole("status")).toHaveAttribute("aria-label", "Загрузка…");
    expect(container.querySelectorAll(".skeleton__line")).toHaveLength(2);
  });

  it("по умолчанию рисует три строки", () => {
    const { container } = render(<Skeleton />);
    expect(container.querySelectorAll(".skeleton__line")).toHaveLength(3);
  });

  it("AnalysisSkeleton сообщает aria-busy и содержит доску", () => {
    const { container } = render(<AnalysisSkeleton />);
    expect(screen.getByLabelText("Loading analysis")).toHaveAttribute(
      "aria-busy",
      "true",
    );
    expect(container.querySelector(".skeleton--board")).toBeInTheDocument();
    expect(container.querySelectorAll(".skeleton__line").length).toBeGreaterThan(
      0,
    );
  });
});
