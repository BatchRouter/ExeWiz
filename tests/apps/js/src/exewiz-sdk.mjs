import { join } from 'node:path';

export function available() {
  return process.env.EXEWIZ_SDK_VERSION === '1';
}

export function get(name) {
  if (!available()) throw new Error('ExeWiz SDK v1 is unavailable');
  const value = process.env[name];
  if (value === undefined) throw new Error('Missing ExeWiz SDK field ' + name);
  return value;
}

export function savePath(slot) {
  if (typeof slot !== 'string' || slot.length < 1 || slot.length > 64 ||
      !/^[a-z0-9]/.test(slot) || /[^a-z0-9_-]/.test(slot)) {
    throw new TypeError('Invalid ExeWiz save slot');
  }
  return join(get('EXEWIZ_SAVE_DIR'), 'slot-' + slot + '.txt');
}
