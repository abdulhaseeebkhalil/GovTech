import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/**
 * Utility: merge Tailwind classes safely, removing duplicates/conflicts.
 * Used by Shadcn/Radix UI component primitives throughout the project.
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
