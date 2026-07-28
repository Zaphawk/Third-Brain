import unittest

from app.main import ClientInputError, validate_ingest_item, validate_themes


class ValidationTest(unittest.TestCase):
    def test_ingest_requires_an_object(self) -> None:
        with self.assertRaisesRegex(ClientInputError, 'body must be an object'):
            validate_ingest_item([])

    def test_source_title_matches_the_contract(self) -> None:
        with self.assertRaisesRegex(ClientInputError, 'body.source_title must be a string or null'):
            validate_ingest_item({
                'content_type': 'text',
                'raw_content': 'Research note',
                'source_title': 42,
            })

    def test_theme_name_is_trimmed(self) -> None:
        themes = validate_themes({'themes': [{'name': '  Retail Media  '}]})
        self.assertEqual(themes[0].name, 'Retail Media')
