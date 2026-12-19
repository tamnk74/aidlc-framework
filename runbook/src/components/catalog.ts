import catalog from '../generated/catalog.json';

export interface Command { name: string; args: string; description: string; phase: number; body: string }
export interface Skill { name: string; role: string; description: string; phase: number }
export interface Gate { gate: string; when: string; evidence: string; approvers: string }
export interface Criteria { phase: string; entry: string; exit: string }
export interface Lane { lane: string; when: string; path: string }

export const commands = catalog.commands as Command[];
export const skills = catalog.skills as Skill[];
export const gates = catalog.gates as Gate[];
export const criteria = catalog.criteria as Criteria[];
export const lanes = catalog.lanes as Lane[];
export const people = catalog.people as Record<string, string>;

/** Escape text, then turn `code` spans into <code>, the only markdown the framework tables use inline. */
export function inline(text: string): string {
  const escaped = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  return escaped.replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>').replace(/<br>/g, '<br />').replace(/&lt;br&gt;/g, '<br />');
}

/** A skill's description up to "Use whenever", which is trigger text for Claude rather than for people. */
export function summary(description: string): string {
  return description.split('. Use whenever')[0] + '.';
}
