import { fireEvent, render, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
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

describe("PersonAvatar", () => {
  it("pide al Hub el usuario de GitHub de un nombre de git solo en modo equipo, y lo agrupa", async () => {
    const { hub } = await import("../src/lib/hub");
    const { setPeopleProject } = await import("../src/lib/people");
    const { PersonAvatar } = await import("../src/components/PersonAvatar");
    const spy = vi.spyOn(hub, "githubPeople").mockResolvedValue({ logins: { "Kenneth Reitz": "kennethreitz", "Sin Cuenta": null } });

    setPeopleProject("requests", false);
    const solo = render(<PersonAvatar name="Kenneth Reitz" />);
    await new Promise((r) => setTimeout(r, 120));
    expect(spy).not.toHaveBeenCalled();
    solo.unmount();

    setPeopleProject("requests", true);
    const { container } = render(
      <>
        <PersonAvatar name="Kenneth Reitz" />
        <PersonAvatar name="Sin Cuenta" />
      </>,
    );
    await waitFor(() => expect(container.querySelector("img")).not.toBeNull());
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy).toHaveBeenCalledWith("requests", ["Kenneth Reitz", "Sin Cuenta"]);
    expect(container.querySelector("img")!.getAttribute("src")).toContain("/kennethreitz?");
    expect(container.textContent).toContain("SC");
  });
});
