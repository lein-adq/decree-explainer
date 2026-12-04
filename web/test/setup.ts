import { vi } from "vitest";

// next/font needs the Next compiler; in tests it only has to provide class names.
vi.mock("next/font/google", () => ({
  Inter: () => ({ className: "font-inter", variable: "--font-inter" }),
  Source_Serif_4: () => ({ className: "font-serif", variable: "--font-serif" }),
}));

// notFound() throws a special error in Next; tests assert on it.
vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));
