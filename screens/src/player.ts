// The numbers to show at step n: those <= n. Steps need not start at 1.
export function shown(numbers: number[], n: number): number[] {
  return numbers.filter((x) => x <= n);
}
