// Avatar of a person known by their git name: their GitHub photo when the Hub can resolve the login, initials otherwise.
import { useGithubLogin } from "../lib/people";
import { Avatar } from "./Colorful";

export function PersonAvatar({ name, size = 22 }: { name: string; size?: number }) {
  const login = useGithubLogin(name);
  return <Avatar name={name} size={size} login={login} />;
}
