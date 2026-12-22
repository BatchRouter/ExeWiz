/** A counter whose upper bound comes from the installed settings file. */
export class Tally {
  readonly limit: number;
  private value = 0;

  constructor(settings: string) {
    if (!/^[0-9]{1,3}(?:\r?\n)?$/.test(settings) || Number(settings) === 0) {
      throw new Error("Missing or invalid assets/limit.txt");
    }
    this.limit = Number(settings);
  }

  apply(action: "add" | "undo" | "reset"): number {
    if (action === "reset") this.value = 0;
    else if (action === "add") this.value = Math.min(this.limit, this.value + 1);
    else if (action === "undo") this.value = Math.max(0, this.value - 1);
    else throw new Error("Invalid tally action");
    return this.value;
  }
}
