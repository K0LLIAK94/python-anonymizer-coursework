"""Консольный анонимизатор текста. Python 3.9+, без внешних библиотек."""
import argparse
import re
import sys
from pathlib import Path


LABELS = {
    "url": "Ссылки",
    "email": "E-mail",
    "card": "Номера карт",
    "phone": "Телефоны",
    "date": "Даты",
}

# В одном регулярном выражении каждая именованная группа отвечает
# за отдельный тип. Ссылка маскируется целиком, включая параметры URL.
PATTERNS = {
    "url": r"(?<!\w)(?:https?://|www\.)[^\s<>\x22\x27]+",
    "email": r"(?<![\w.%+\-])[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+",
    "card": r"(?<!\d)(?:[0-9]{4}[ -]?){3}[0-9]{4}(?!\d)",
    "phone": r"(?<![\w+])(?:\+7|[78])[ -]?(?:\([0-9]{3}\)|[0-9]{3})[ -]?[0-9]{3}[ -]?[0-9]{2}[ -]?[0-9]{2}(?!\w)",
    "date": r"(?<!\d)(?:[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{2}[./][0-9]{2}[./][0-9]{4})(?!\d)",
}
COMBINED = re.compile(
    "|".join(f"(?P<{kind}>{pattern})" for kind, pattern in PATTERNS.items()),
    re.IGNORECASE,
)


class TextAnonymizer:
    """Обработка строки и файла с подсчётом совпадений."""

    def anonymize(self, text: str) -> tuple[str, dict[str, int]]:
        stats = dict.fromkeys(LABELS, 0)

        def replace(match: re.Match) -> str:
            kind = match.lastgroup
            value = match.group()
            stats[kind] += 1
            if kind == "email":
                # Убираем имя почтового ящика; домен оставляем по заданию.
                return "***@" + value.split("@", 1)[1]
            if kind == "url":
                # Не маскируем знаки препинания в конце предложения.
                url = value.rstrip(".,;:!?)]}")
                return "*" * len(url) + value[len(url):]
            # Сохраняем пробелы, дефисы и другие разделители;
            # все цифры заменяем звёздочками.
            return re.sub(r"[0-9]", "*", value)

        result = COMBINED.sub(replace, text)
        return result, stats

    def process_file(
        self, source: Path, destination: Path, encoding: str = "utf-8"
    ) -> dict[str, int]:
        if source.resolve() == destination.resolve():
            raise ValueError("Исходный и выходной файлы должны различаться.")
        # newline="" сохраняет исходные переводы строк.
        with source.open("r", encoding=encoding, newline="") as file:
            content = file.read()
        result, stats = self.anonymize(content)
        # Режим x не позволяет случайно перезаписать существующий файл.
        with destination.open("x", encoding=encoding, newline="") as file:
            file.write(result)
        return stats


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Поиск и маскирование персональных данных в текстовом файле"
    )
    parser.add_argument("input", type=Path, help="Путь к исходному файлу")
    parser.add_argument("-o", "--output", type=Path, help="Путь к новой копии")
    parser.add_argument("--encoding", default="utf-8", help="Кодировка (по умолчанию UTF-8)")
    args = parser.parse_args(argv)
    source = args.input
    destination = args.output or source.with_name(source.stem + "_masked" + source.suffix)
    try:
        stats = TextAnonymizer().process_file(source, destination, args.encoding)
    except (OSError, UnicodeError, LookupError, ValueError) as error:
        # Не выводим исходный текст и найденные значения.
        print(f"Ошибка обработки: {type(error).__name__}. Проверьте путь, "
              "кодировку и отсутствие выходного файла.", file=sys.stderr)
        return 1

    print("Статистика найденных совпадений:")
    for kind, title in LABELS.items():
        print(f"{title}: {stats[kind]}")
    print(f"Всего: {sum(stats.values())}")
    print(f"Копия сохранена: {destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
