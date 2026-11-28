import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ReadinessRing } from "@/components/ReadinessRing";
import { GapChart } from "@/features/gaps/GapChart";

describe("ReadinessRing", () => {
  it("announces the value and band", () => {
    render(<ReadinessRing value={72.4} />);
    expect(screen.getByRole("img", { name: /72 percent, interview ready/i })).toBeInTheDocument();
  });
  it("handles no analysis yet", () => {
    render(<ReadinessRing value={null} />);
    expect(screen.getByText("Run a gap analysis")).toBeInTheDocument();
  });
});

describe("GapChart", () => {
  it("describes the chart data for screen readers", () => {
    render(<GapChart byCategory={{ web: 50, data: 25, ml: 100 }} />);
    expect(screen.getByRole("img", { name: /Data 25%, Machine learning 100%, Web 50%/ })).toBeInTheDocument();
  });
  it("shows a message with no data", () => {
    render(<GapChart byCategory={{}} />);
    expect(screen.getByText("No category data.")).toBeInTheDocument();
  });
});
