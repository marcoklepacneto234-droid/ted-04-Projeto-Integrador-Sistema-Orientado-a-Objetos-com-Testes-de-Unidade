"""Agenda: coleção ordenada de atendimentos com visões por dia, semana e status (RF07, RF15)."""

from datetime import date, datetime, timedelta

from .atendimento import Atendimento, StatusAtendimento


class Agenda:
    """Agregação de atendimentos ordenados cronologicamente.

    Cada filtro devolve uma nova :class:`Agenda`, permitindo encadear
    ``agenda.do_dia(d).por_status(...)``.
    """

    def __init__(self, atendimentos=()):
        self._atendimentos = sorted(atendimentos)

    def do_dia(self, dia):
        if isinstance(dia, datetime):
            dia = dia.date()
        return Agenda(a for a in self._atendimentos if a.inicio.date() == dia)

    def da_semana(self, dia_referencia):
        """Segunda a domingo da semana que contém ``dia_referencia``."""
        if isinstance(dia_referencia, datetime):
            dia_referencia = dia_referencia.date()
        segunda = dia_referencia - timedelta(days=dia_referencia.weekday())
        domingo = segunda + timedelta(days=6)
        return Agenda(a for a in self._atendimentos if segunda <= a.inicio.date() <= domingo)

    def por_status(self, *status):
        """Sem argumentos devolve tudo; com um ou mais status, só os correspondentes (RF15)."""
        if not status:
            return Agenda(self._atendimentos)
        alvo = {s if isinstance(s, StatusAtendimento) else StatusAtendimento(s) for s in status}
        return Agenda(a for a in self._atendimentos if a.status in alvo)

    def visiveis_para(self, usuario):
        return Agenda(a for a in self._atendimentos if usuario.pode_visualizar(a))

    def ocupacao(self, dia, hora_inicio=8, hora_fim=18, passo_min=60):
        """Lista de ``(inicio, fim, 'ocupado'|'livre')`` para o dia (agenda semanal, RF07)."""
        if isinstance(dia, datetime):
            dia = dia.date()
        atuais = [a for a in self._atendimentos if a.ocupa_horario]
        cursor = datetime.combine(dia, datetime.min.time()) + timedelta(hours=hora_inicio)
        limite = datetime.combine(dia, datetime.min.time()) + timedelta(hours=hora_fim)
        faixas = []
        while cursor < limite:
            fim = min(cursor + timedelta(minutes=passo_min), limite)
            ocupado = any(a.sobrepoe_janela(cursor, fim) for a in atuais)
            faixas.append((cursor, fim, "ocupado" if ocupado else "livre"))
            cursor = fim
        return faixas

    # --- métodos especiais ---------------------------------------------------
    def __len__(self):
        return len(self._atendimentos)

    def __iter__(self):
        return iter(self._atendimentos)

    def __getitem__(self, indice):
        return self._atendimentos[indice]

    def __contains__(self, atendimento):
        return atendimento in self._atendimentos

    def __repr__(self):
        return f"Agenda({len(self)} atendimentos)"
