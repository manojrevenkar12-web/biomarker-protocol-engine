import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { vi } from "vitest";
import Page from "@/app/page";
import type { Results } from "@/shared/types";

const real = JSON.parse(readFileSync(resolve(__dirname, "../public/data/results.json"), "utf8")) as Results;

function serve(body: unknown, ok = true) {
  vi.stubGlobal("fetch", vi.fn(async () => ({ ok, status: ok ? 200 : 500, json: async () => body })));
}

test("shows a loading state, then the urgent case first with its banner", async () => {
  serve(real);
  render(<Page />);
  expect(screen.getByRole("status", { name: "Loading results" })).toBeTruthy();
  const banner = await screen.findByRole("alert");
  expect(banner.textContent).toMatch(/Call today/);
  expect(banner.textContent).toMatch(/not by the model/);
});

test("every finding opens the passage it cites", async () => {
  serve(real);
  render(<Page />);
  await screen.findByRole("alert");
  const button = screen.getAllByRole("button", { name: /^Source:/ })[0]!;
  fireEvent.click(button);
  expect(button.getAttribute("aria-expanded")).toBe("true");
  expect(document.querySelector("blockquote")?.textContent?.length).toBeGreaterThan(20);
});

test("a case from a new lab says what was put aside", async () => {
  serve(real);
  render(<Page />);
  await screen.findByRole("alert");
  fireEvent.click(screen.getAllByRole("button", { name: /New lab, unfamiliar names/ })[0]!);
  await waitFor(() => expect(screen.getByText(/confirm the lab's test names/)).toBeTruthy());
});

test("the release view shows the gate decision for every design", async () => {
  serve(real);
  render(<Page />);
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("tab", { name: "Should it ship?" }));
  expect(screen.getAllByText("Ships")).toHaveLength(real.designs.filter((d) => d.gate.passed).length);
  expect(screen.getByText(new RegExp(`${real.held} of ${real.total} held`))).toBeTruthy();
});

test("a failed load explains how to fix it and can retry", async () => {
  serve({}, false);
  render(<Page />);
  expect((await screen.findByRole("alert")).textContent).toMatch(/python -m bpe.cli export/);
  serve(real);
  fireEvent.click(screen.getByRole("button", { name: "Load again" }));
  expect((await screen.findByRole("alert")).textContent).toMatch(/Call today/);
});

test("no cases gives an empty state, not a blank page", async () => {
  serve({ ...real, cases: [] });
  render(<Page />);
  expect(await screen.findByText("No cases to review")).toBeTruthy();
});
