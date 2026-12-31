"""
core/nav_history.py — histórico de navegação (Voltar / Avançar) dentro do livro.

Usado para `Alt+←` / `Alt+→` após saltos pelo Sumário, Busca, Marcadores,
Grifos ou Barra de Tempo. Sem dependência de UI para facilitar testes.
"""
from __future__ import annotations

_MAX_HISTORY = 50


class NavHistory:
    """Pilha de histórico back/forward de posições `(page, chunk_idx)`."""

    def __init__(self, max_entries: int = _MAX_HISTORY):
        self._max = max(1, int(max_entries))
        self._back: list[tuple[int, int]] = []
        self._forward: list[tuple[int, int]] = []

    def clear(self) -> None:
        self._back.clear()
        self._forward.clear()

    def record(self, page: int, chunk_idx: int = 0) -> None:
        """Registra a posição atual antes de um salto para outra página."""
        pos = (int(page), int(chunk_idx))
        if self._back and self._back[-1][0] == pos[0]:
            self._back[-1] = pos
        else:
            self._back.append(pos)
            if len(self._back) > self._max:
                del self._back[:-self._max]
        self._forward.clear()

    def can_go_back(self) -> bool:
        return bool(self._back)

    def can_go_forward(self) -> bool:
        return bool(self._forward)

    def back(self, current_page: int, current_chunk: int = 0) -> tuple[int, int] | None:
        """Retorna a posição anterior ou None se o histórico estiver vazio."""
        if not self._back:
            return None
        target = self._back.pop()
        self._forward.append((int(current_page), int(current_chunk)))
        return target

    def forward(self, current_page: int, current_chunk: int = 0) -> tuple[int, int] | None:
        """Retorna a próxima posição ou None se não houver para onde avançar."""
        if not self._forward:
            return None
        target = self._forward.pop()
        self._back.append((int(current_page), int(current_chunk)))
        return target
