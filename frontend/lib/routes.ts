export function projectHref(id: string): string {
  return `/projects?id=${encodeURIComponent(id)}`;
}

export function clipHref(id: string): string {
  return `/clips?id=${encodeURIComponent(id)}`;
}
