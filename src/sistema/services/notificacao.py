"""Envio de e-mails (RF18) atrás de uma abstração, para permitir trocar a implementação."""

from abc import ABC, abstractmethod


class EnviadorEmail(ABC):
    @abstractmethod
    def enviar(self, destinatario, assunto, corpo):
        """Envia (ou simula o envio de) um e-mail."""


class EnviadorEmailMemoria(EnviadorEmail):
    """Guarda as mensagens em uma lista; usado em testes."""

    def __init__(self):
        self.enviados = []

    def enviar(self, destinatario, assunto, corpo):
        self.enviados.append({"para": destinatario, "assunto": assunto, "corpo": corpo})


class EnviadorEmailConsole(EnviadorEmail):
    """Imprime o e-mail no terminal (demonstração sem servidor SMTP)."""

    def enviar(self, destinatario, assunto, corpo):
        print(f"\n--- E-mail para {destinatario} ---\nAssunto: {assunto}\n{corpo}\n---")
