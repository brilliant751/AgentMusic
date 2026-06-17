from __future__ import annotations


class MemoryService:
    def merge_with_current_instruction(self, memory: dict, instruction: dict) -> dict:
        merged = dict(memory)
        if "language" in instruction and instruction["language"]:
            merged["language"] = instruction["language"]
        return merged

