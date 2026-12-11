import { test, expect, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
import path from "node:path";

const fixture = (s: string) => path.resolve("..", "fixtures", s + ".csv");
async function prepare(page: Page) {
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Source room", exact: true }),
  ).toBeVisible();
  // Reset current logical source through the real session and API, never mock application responses.
  const session = await page.request.get("/api/session");
  const body = {
    name: "Fieldwork Supply · December buy",
    as_of: "2026-12-11",
    catalog_csv: await readFile(fixture("catalog"), "utf8"),
    suppliers_csv: await readFile(fixture("suppliers"), "utf8"),
    sales_csv: await readFile(fixture("sales"), "utf8"),
  };
  const imported = await page.request.post("/api/datasets", {
    headers: { "x-nextlot-csrf": (await session.json()).csrf },
    data: body,
  });
  expect(imported.ok()).toBeTruthy();
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Build purchase proposal", exact: true }),
  ).toBeVisible();
}
async function create(page: Page, budget = "2400") {
  await page.getByLabel("Cash budget", { exact: false }).fill(budget);
  await page
    .getByRole("button", { name: "Build purchase proposal", exact: true })
    .click();
  await expect(page.getByRole("status")).toContainText(
    "Proposal calculated and saved",
  );
}
async function attribution(page: Page, note: string) {
  await page
    .getByRole("textbox", { name: "Recorded by", exact: true })
    .fill("Browser example buyer");
  await page
    .getByRole("textbox", { name: "Review note", exact: true })
    .fill(note);
}

test("fresh workspace imports the original synthetic example", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Good buying starts with the source." }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Load example workspace", exact: true })
    .click();
  await expect(page.getByRole("button", { name: /^Inspect / })).toHaveCount(8);
  await expect(page.getByText("Data hold", { exact: true })).toHaveCount(2);
});

test("three actual file uploads are validated and imported", async ({
  page,
}) => {
  await prepare(page);
  await page.getByRole("button", { name: "Source room", exact: true }).click();
  await page
    .getByLabel("Dataset name", { exact: true })
    .fill("Actual CSV upload example");
  await page.getByLabel("Planning date", { exact: true }).fill("2026-12-11");
  await page
    .getByLabel("Upload Product catalog", { exact: true })
    .setInputFiles(fixture("catalog"));
  await page
    .getByLabel("Upload Supplier terms", { exact: true })
    .setInputFiles(fixture("suppliers"));
  await page
    .getByLabel("Upload Sales & availability", { exact: true })
    .setInputFiles(fixture("sales"));
  await expect(
    page.getByText("855 data rows ready", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Validate & import source", exact: true })
    .click();
  await expect(page.getByRole("status")).toContainText(
    "validated and saved atomically",
  );
  await expect(page.locator(".source-summary")).toContainText("855 daily rows");
});

test("real proposal respects freight and budget and exposes forecast comparisons", async ({
  page,
}) => {
  await prepare(page);
  await create(page);
  await expect(page.locator(".purchase-total")).toContainText("$2,394.00");
  await expect(page.locator(".purchase-total")).toContainText("$68.00");
  await expect(page.locator(".budget-caption")).toContainText(
    "$6.00 unallocated",
  );
  await expect(page.locator(".model-table tbody tr")).toHaveCount(3);
  await expect(page.locator(".model-table .winner")).toContainText(
    "Weekday mean",
  );
  await expect(
    page.getByRole("img", { name: /Daily demand for Pour-over kettle/ }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Purchase proposal CSV", exact: true }),
  ).toHaveCount(0);
});

test("availability and short history block automatic buying with visible reasons", async ({
  page,
}) => {
  await prepare(page);
  await create(page);
  await page
    .getByRole("button", { name: "Inspect Ribbed storage jar", exact: true })
    .click();
  await expect(
    page.getByRole("region", { name: "Product evidence" }),
  ).toContainText("Fewer than 80%");
  await page
    .getByRole("button", { name: "Inspect Travel tumbler · new", exact: true })
    .click();
  await expect(
    page.getByRole("region", { name: "Product evidence" }),
  ).toContainText("At least 70 calendar days");
  await page
    .getByRole("button", { name: "Review quantities", exact: true })
    .click();
  await expect(
    page.getByRole("spinbutton", {
      name: "Travel tumbler · new quantity",
      exact: true,
    }),
  ).toBeDisabled();
});

test("intersecting search and supplier filters also select relevant evidence", async ({
  page,
}) => {
  await prepare(page);
  await create(page);
  await page
    .getByLabel("Filter supplier", { exact: true })
    .selectOption("FORM");
  await page
    .getByRole("textbox", { name: "Search products", exact: true })
    .fill("carafe");
  await expect(page.getByRole("button", { name: /^Inspect / })).toHaveCount(0);
  await expect(
    page.getByText("No products match these filters.", { exact: false }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Clear filters", exact: true })
    .click();
  await page
    .getByLabel("Filter supplier", { exact: true })
    .selectOption("WELL");
  await expect(page.getByRole("button", { name: /^Inspect / })).toHaveCount(2);
  await expect(
    page.getByRole("region", { name: "Product evidence" }),
  ).toContainText("Replacement filter");
});

test("manual pack violation is refused without changing the proposal", async ({
  page,
}) => {
  await prepare(page);
  await create(page);
  await page
    .getByRole("button", { name: "Review quantities", exact: true })
    .click();
  await page
    .getByRole("spinbutton", { name: "Pour-over kettle quantity", exact: true })
    .fill("31");
  await attribution(page, "Check that a partial case cannot be accepted.");
  await page
    .getByRole("button", { name: "Save quantity review", exact: true })
    .click();
  await expect(page.getByRole("alert")).toContainText("case-pack quantity");
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(page.locator(".sheet-actions")).toContainText("Revision 1");
});

test("reasoned override, approval, actual downloads and reload retain the reviewed snapshot", async ({
  page,
}) => {
  await prepare(page);
  await create(page);
  await page
    .getByRole("button", { name: "Review quantities", exact: true })
    .click();
  await page
    .getByRole("spinbutton", {
      name: "Replacement filter quantity",
      exact: true,
    })
    .fill("20");
  await attribution(
    page,
    "Hold one filter case until shelf count is confirmed.",
  );
  await page
    .getByRole("button", { name: "Save quantity review", exact: true })
    .click();
  await expect(page.locator(".purchase-total")).toContainText("$2,366.00");
  await page
    .getByRole("button", { name: "Approve proposal", exact: true })
    .click();
  await expect(
    page.getByRole("button", {
      name: "Approve & freeze snapshot",
      exact: true,
    }),
  ).toBeDisabled();
  await attribution(
    page,
    "Reviewed cash cap, terms and pre-arrival shortage risk.",
  );
  await page
    .getByRole("button", { name: "Approve & freeze snapshot", exact: true })
    .click();
  await expect(page.locator(".approved-download")).toContainText(
    "Nothing sent to suppliers",
  );
  const csvPromise = page.waitForEvent("download");
  await page
    .getByRole("link", { name: "Purchase proposal CSV", exact: true })
    .click();
  const csvDownload = await csvPromise;
  const csv = await readFile((await csvDownload.path())!, "utf8");
  expect(csv).toContain("approved_proposal_not_sent");
  expect(csv).toMatch(/FLD-05,Replacement filter,20,280,5600/);
  await page.reload();
  await expect(page.locator(".sheet-actions")).toContainText("Revision 3");
  await expect(
    page.getByRole("button", { name: "Review quantities", exact: true }),
  ).toBeDisabled();
  await page.getByRole("button", { name: /^Plan journal/ }).click();
  await expect(page.locator(".event-list li")).toHaveCount(3);
  const evidencePromise = page.waitForEvent("download");
  await page
    .getByRole("link", { name: "Download decision evidence", exact: true })
    .click();
  const evidence = JSON.parse(
    await readFile((await (await evidencePromise).path())!, "utf8"),
  );
  expect(evidence.event_chain_valid).toBe(true);
  expect(evidence.summary.total_cents).toBe(236600);
});

test("zero cash makes an explicit hold proposal and disables approval", async ({
  page,
}) => {
  await prepare(page);
  await create(page, "0");
  await expect(page.locator(".purchase-total .all-in")).toContainText("$0.00");
  await expect(
    page.getByRole("button", { name: "Approve proposal", exact: true }),
  ).toBeDisabled();
  await expect(
    page.getByText("No supplier orders fit this proposal.", { exact: false }),
  ).toBeVisible();
});

test("replacing a source blocks stale approvals and a new calculation restores current inputs", async ({
  page,
}) => {
  await prepare(page);
  await create(page);
  await page.getByRole("button", { name: "Source room", exact: true }).click();
  await page
    .getByRole("button", { name: "Load sample into form", exact: true })
    .click();
  await expect(
    page.getByRole("textbox", { name: "Product catalog CSV", exact: true }),
  ).not.toHaveValue("");
  const catalog = await readFile(fixture("catalog"), "utf8");
  await page
    .getByRole("textbox", { name: "Product catalog CSV", exact: true })
    .fill(catalog.replace("Pour-over kettle", "Pour-over kettle changed"));
  await page
    .getByRole("button", { name: "Validate & import source", exact: true })
    .click();
  await expect(page.getByRole("status")).toContainText("validated and saved");
  await page.getByRole("button", { name: "Buying desk", exact: true }).click();
  await expect(
    page.getByText("This plan uses earlier source inputs.", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Approve proposal", exact: true }),
  ).toBeDisabled();
  await create(page);
  await expect(
    page.getByRole("button", {
      name: "Inspect Pour-over kettle changed",
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Approve proposal", exact: true }),
  ).toBeEnabled();
});

test("cent budgets use whole minor units without floating-point rejection", async ({
  page,
}) => {
  await prepare(page);
  await create(page, "0.29");
  await expect(page.locator(".budget-caption")).toContainText(
    "$0.29 unallocated from $0.29",
  );
  await expect(
    page.getByRole("button", { name: "Approve proposal", exact: true }),
  ).toBeDisabled();
});

for (const width of [320, 390, 768, 1440])
  test(`all four workspace views fit ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 1000 });
    await prepare(page);
    await create(page);
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    for (const name of [
      "Buying desk",
      "Source room",
      "Plan journal",
      "How it works",
    ]) {
      await page
        .getByRole("button", {
          name: name === "Plan journal" ? /^Plan journal/ : name,
          exact: name !== "Plan journal",
        })
        .click();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth,
        ),
      ).toBe(true);
    }
    expect(errors).toEqual([]);
  });
