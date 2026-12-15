import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
export const cn = (...args: ClassValue[]) => twMerge(clsx(args));
export type WithElementRef<T> = T & { ref?: any };
