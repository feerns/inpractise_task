import re
from urllib.parse import quote
from bs4 import BeautifulSoup


from models import Toc, Part, Item, PrefaceItem, AppendixItem, IndexCfs, TocRowData


class TocParser:
    """
    Parses a 10-K HTML soup object to extract a structured Table of Contents.
    """
    # Regex to identify Item labels
    ITEM_REGEX = re.compile(
        r'^\s*(item\s+[\d\w\.]+|(?:\d+\.)|(?:\d+\w\.))\b',
        re.IGNORECASE
    )

    # regex to identify Note headers
    NOTES_HEADER_REGEX = re.compile(
        r'^\s*Note\s+[\d\w]+[\.:]?\b',
        re.IGNORECASE
    )

    def __init__(self, soup: BeautifulSoup, base_url: str):
        self.soup = soup
        self.base_url = base_url
        self.toc_table: BeautifulSoup | None = None

        self.current_state: str = "preface"
        self.current_part: Part | None = None
        self.current_index_object: IndexCfs | None = None

        self.preface_items: list[PrefaceItem] = []
        self.parts: list[Part] = []
        self.appendix_items: list[AppendixItem] = []

        self.notes_count: int = 0
        self.table_count: int = 0

    def count_notes(self):
        self._count_financial_notes()
        return self.notes_count

    def parse(self) -> Toc:
        # Find and parse the ToC table
        self.toc_table = self._find_toc_table()

        if not self.toc_table:
            print("Warning: Could not find a <table>-based ToC.")
            return Toc(preface=[], parts=[], appendix=[])

        self._iterate_rows()
        self._finalize_parse()

        if self.toc_table:
            self.table_count = 1

        return Toc.model_validate({
            'preface': self.preface_items,
            'parts': self.parts,
            'appendix': self.appendix_items
        })

    def _count_financial_notes(self):
        """
        Scan for financial notes in bold tags.
        """
        found_notes = set()

        bold_tags = self.soup.find_all(['b', 'strong'])

        for tag in bold_tags:
            text = tag.get_text(strip=True)

            # Check if the text matches our note header regex
            match = self.NOTES_HEADER_REGEX.match(text)

            if match:
                # Use the matched text (e.g., "Note 1") as the unique key
                note_identifier = match.group(0).lower().strip(".:")
                found_notes.add(note_identifier)

        # We do a +1 to match human counting, which is used in the original document
        if len(found_notes) > 0:
            self.notes_count = len(found_notes) + 1
        else:
            self.notes_count = 0

    def _find_toc_table(self) -> BeautifulSoup | None:
        """Heuristic to find the main ToC table."""
        for table in self.soup.find_all('table'):
            text = table.get_text(strip=True)
            if "part" in text.lower() and "item" in text.lower():
                return table
        return None

    def _parse_row_data(self, row: BeautifulSoup) -> TocRowData | None:
        """
        Parses a <tr> element into a structured data object.
        """
        cells = row.find_all('td')
        if not cells or len(cells) < 2:
            return None

        cell_texts = [c.get_text(strip=True) for c in cells]
        label = cell_texts[0]
        title = cell_texts[1]
        page_label = cell_texts[-1]

        if not label and not title and not page_label:
            return None

        return TocRowData(
            label=label,
            title=title,
            page_label=page_label,
            base_url=self.base_url
        )

    def _iterate_rows(self):
        """Loops over table rows and delegate to the correct handler."""
        for row in self.toc_table.find_all('tr'):
            row_data = self._parse_row_data(row)
            if not row_data:
                continue

            check_text_label = row_data.label.lower().strip()
            check_text_title = row_data.title.lower().strip()

            if check_text_label.startswith("part") or check_text_title.startswith("part"):
                self._handle_part_row(row_data)

            elif self.ITEM_REGEX.match(check_text_label):
                self._handle_item_row(row_data)

            elif self.current_state == "preface":
                self._handle_preface_row(row_data)

            else:
                self._handle_appendix_row(row_data)

    def _handle_part_row(self, row: TocRowData):
        """Parse 'Part' items."""
        self._finalize_parse()
        self.current_state = "part"
        self.current_index_object = None
        display_label = row.label if row.label.strip() else row.title

        self.current_part = Part.model_validate({
            'part': display_label,
            'page_label': row.page_label,
            'href': f'{row.base_url}#:~:text={quote(display_label)}',
            'items': []
        })

    def _handle_item_row(self, row: TocRowData):
        """Parse 'Item' sections."""
        self.current_state = "part"
        self.current_index_object = None

        if self.current_part:
            item_href_text = quote(f"{row.label} {row.title}")
            item_href = f'{self.base_url}#:~:text={item_href_text}'
            item = Item(
                label=row.label,
                title=row.title or "",
                page_label=row.page_label,
                href=item_href
            )
            self.current_part.items.append(item)
        else:
            print(f"Warning: Found Item '{row.label}' but no current Part. Skipping.")

    def _handle_preface_row(self, row: TocRowData):
        """Parse 'Preface' item."""
        display_label = row.label if row.label.strip() else row.title
        if not display_label:
            return

        item = PrefaceItem.model_validate({
            'title': display_label,
            'page_label': row.page_label,
            'href': f'{row.base_url}#:~:text={quote(display_label)}'
        })
        self.preface_items.append(item)

    def _handle_appendix_row(self, row: TocRowData):
        """
        Handles the complex logic for 'Appendix' rows.
        """
        self.current_state = "appendix"
        display_label = row.label if row.label.strip() else row.title
        if not display_label:
            return

        check_label = display_label.strip()
        href = f'{self.base_url}#:~:text={quote(check_label)}'

        # Check for "Index to FS" parent row
        if check_label.upper().startswith("INDEX TO"):
            self.current_index_object = IndexCfs.model_validate({
                'label': display_label,
                'page_label': row.page_label,
                'href': href,
                'statements_index': [],
            })
            appendix_item = AppendixItem.model_validate({
                'title': display_label,
                'page_label': row.page_label,
                'href': href,
                'index_cfs': self.current_index_object
            })
            self.appendix_items.append(appendix_item)

        # Check for "Index to FS" child row
        elif self.current_index_object is not None:

            # ANY child row is just a regular statement/note link
            statement = PrefaceItem(
                title=display_label,
                page_label=row.page_label,
                href=href
            )
            self.current_index_object.statements_index.append(statement)

        # Check for simple appendix item
        else:
            appendix_item = AppendixItem(
                title=display_label,
                page_label=row.page_label,
                href=href,
                index_cfs=None
            )
            self.appendix_items.append(appendix_item)

    def _finalize_parse(self):
        """Saves the last part being worked on to the parts list."""
        if self.current_part:
            self.parts.append(self.current_part)
            self.current_part = None