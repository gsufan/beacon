import { fireEvent, render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Avatar } from "../src/components/Colorful";

describe("Avatar", () => {
  it("muestra las iniciales si no hay usuario de GitHub", () => {
    const { container } = render(<Avatar name="Nate Prewitt" />);
    expect(container.textContent).toBe("NP");
    expect(container.querySelector("img")).toBeNull();
  });

  it("muestra la foto de GitHub y vuelve a las iniciales si no carga", () => {
    const { container } = render(<Avatar name="Nate Prewitt" login="nateprewitt" size={24} />);
    const img = container.querySelector("img")!;
    expect(img.getAttribute("src")).toBe("https://avatars.githubusercontent.com/nateprewitt?s=48");
    fireEvent.error(img);
    expect(container.querySelector("img")).toBeNull();
    expect(container.textContent).toBe("NP");
  });
});
