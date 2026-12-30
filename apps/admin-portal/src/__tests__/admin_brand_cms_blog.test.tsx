import { BrandProvider, type RequestOptions } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AdminBlogEditor } from "../components/AdminBlogEditor";
import { AdminBrandStudioPanel } from "../components/AdminBrandStudioPanel";
import { AdminCmsPanel } from "../components/AdminCmsPanel";
import { useAdminSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn<(path: string, options?: RequestOptions) => Promise<unknown>>(),
}));

vi.mock("../../../../packages/ui/src/api-client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../../../packages/ui/src/api-client")>()),
  apiRequest: mockApiRequest,
}));

let root: Root | null = null;
let container: HTMLDivElement;
let client: QueryClient;

const superAdminUser = {
  id: "admin-1",
  email: "admin@socionai.example.com",
  full_name: "Platform Admin",
  is_active: true,
  is_verified: true,
  is_platform_admin: true,
  platform_role: "SUPER_ADMIN",
};

async function flush(): Promise<void> {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 40));
  });
}

function setNativeValue(el: HTMLInputElement | HTMLTextAreaElement, value: string): void {
  const proto =
    el instanceof HTMLTextAreaElement
      ? HTMLTextAreaElement.prototype
      : HTMLInputElement.prototype;
  const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
  setter?.call(el, value);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
}

describe("AdminBrandStudioPanel, AdminCmsPanel & AdminBlogEditor", () => {
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    useAdminSessionStore.setState({
      user: superAdminUser,
      accessToken: "adm-tok",
      hydrated: true,
    });
    mockApiRequest.mockReset();
  });

  afterEach(async () => {
    if (root) {
      await act(async () => {
        root?.unmount();
      });
      root = null;
    }
    container.remove();
    client.clear();
  });

  it("AdminBrandStudioPanel hydrates draft brand version and saves draft updates", async () => {
    const sampleBrand = {
      id: "bv-1",
      version: 3,
      status: "DRAFT",
      product_name: "SocionAI",
      short_name: "Socion",
      tagline: "Enterprise AI Marketing",
      description: "Unified marketing automation suite",
      support_email: "support@socionai.example.com",
      palette_tokens: { primary: "#0F766E" },
      typography_tokens: { sans: "Inter" },
      component_styles: {},
      navigation_schema: {},
      third_party_licenses: [],
    };
    mockApiRequest.mockImplementation(async (path, opts) => {
      if (path === "/api/v1/public/bootstrap") {
        return { success: true, data: { product_name: "SocionAI" } };
      }
      if (path === "/api/v1/platform/branding/draft" && opts?.method === "PUT") {
        return { success: true, data: { ...sampleBrand, tagline: "Updated tagline" } };
      }
      if (path === "/api/v1/platform/branding/draft") {
        return { success: true, data: sampleBrand };
      }
      if (path === "/api/v1/platform/branding/versions") {
        return { success: true, data: [sampleBrand] };
      }
      return { success: true, data: null };
    });

    await act(async () => {
      root = createRoot(container);
      root.render(
        <QueryClientProvider client={client}>
          <BrandProvider>
            <AdminBrandStudioPanel />
          </BrandProvider>
        </QueryClientProvider>,
      );
    });
    await flush();

    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/platform/branding/draft",
      expect.objectContaining({ accessToken: "adm-tok" }),
    );
    const productNameInput = container.querySelector("input") as HTMLInputElement;
    expect(productNameInput?.value).toBe("SocionAI");

    const saveBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Save Draft"),
    );
    expect(saveBtn).toBeTruthy();
    await act(async () => {
      saveBtn?.click();
    });
    await flush();

    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/platform/branding/draft",
      expect.objectContaining({ method: "PUT", accessToken: "adm-tok" }),
    );
    expect(container.textContent).toContain("Brand draft saved.");
  });

  it("AdminCmsPanel lists CMS pages, hydrates active page fields, and publishes", async () => {
    const landingPage = {
      id: "cms-1",
      slug: "landing",
      title: "SocionAI Home",
      page_type: "MARKETING",
      status: "PUBLISHED",
      seo_title: "SocionAI Platform",
      seo_description: "Enterprise marketing AI",
      published_version: 2,
      sections: [{ type: "hero", heading: "Grow faster" }],
    };
    mockApiRequest.mockImplementation(async (path, opts) => {
      if (path === "/api/v1/platform/cms/pages") {
        return { success: true, data: [landingPage] };
      }
      if (path === "/api/v1/platform/cms/pages/landing/publish" && opts?.method === "POST") {
        return { success: true, data: { ...landingPage, published_version: 3 } };
      }
      return { success: true, data: landingPage };
    });

    await act(async () => {
      root = createRoot(container);
      root.render(
        <QueryClientProvider client={client}>
          <AdminCmsPanel />
        </QueryClientProvider>,
      );
    });
    await flush();

    expect(container.textContent).toContain("/landing");
    expect(container.textContent).toContain("Editing /landing");

    const publishBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Publish Page"),
    );
    expect(publishBtn).toBeTruthy();
    await act(async () => {
      publishBtn?.click();
    });
    await flush();

    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/platform/cms/pages/landing/publish",
      expect.objectContaining({ method: "POST", includeIdempotencyKey: true }),
    );
    expect(container.textContent).toContain("Published /landing (v3) live.");
  });

  it("AdminBlogEditor restricts access to SUPER_ADMIN and loads/publishes a draft with confirmation", async () => {
    useAdminSessionStore.setState({
      user: { ...superAdminUser, platform_role: "OPS_VIEWER" },
    });
    await act(async () => {
      root = createRoot(container);
      root.render(<AdminBlogEditor />);
    });
    expect(container.innerHTML).toBe("");

    await act(async () => {
      useAdminSessionStore.setState({ user: superAdminUser });
    });
    mockApiRequest.mockImplementation(async (path, opts) => {
      if (path === "/api/v1/platform/blog/posts/launch-update" && opts?.method === "POST") {
        return { success: true, data: {} };
      }
      if (path === "/api/v1/platform/blog/posts/launch-update") {
        return {
          success: true,
          data: {
            title: "Launch Update",
            summary: "Summary copy",
            paragraphs: ["First paragraph."],
            version: 4,
          },
        };
      }
      return { success: true, data: {} };
    });

    await act(async () => {
      root?.render(<AdminBlogEditor />);
    });

    const slugInput = container.querySelector("input") as HTMLInputElement;
    await act(async () => {
      setNativeValue(slugInput, "launch-update");
    });

    const loadBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Load draft"),
    );
    await act(async () => {
      loadBtn?.click();
    });
    await flush();
    expect(container.textContent).toContain("Draft loaded.");

    const publishBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Publish article"),
    );
    await act(async () => {
      publishBtn?.click();
    });
    const confirmBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Confirm public publish"),
    );
    expect(confirmBtn).toBeTruthy();
    await act(async () => {
      confirmBtn?.click();
    });
    await flush();

    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/platform/blog/posts/launch-update/publish?version=4",
      expect.objectContaining({ method: "POST", includeIdempotencyKey: true }),
    );
    expect(container.textContent).toContain("Article published.");
  });
});
