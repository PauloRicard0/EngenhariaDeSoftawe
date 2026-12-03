"""Telas e blocos retirados: configurações salvas antes continuam abrindo, sem o item retirado."""
import unittest

import layout
import page_content


class RetiredTvSection(unittest.TestCase):
    def test_saved_playlist_profile_durations_and_schedule_drop_recorded_flow(self):
        tv = {'playlist': ['executive', 'recorded_flow', 'flow'],
              'profiles': {'tv': {'playlist': ['recorded_flow', 'queue'], 'durations': {'recorded_flow': 20, 'queue': 30},
                                  'schedule': [{'start': '07:00', 'end': '08:00', 'screen': 'recorded_flow'},
                                               {'start': '09:00', 'end': '10:00', 'screen': 'queue'}]}}}
        saved = layout.normalize_layout({'tv': tv})['tv']
        self.assertEqual(saved['playlist'], ['executive', 'flow'])
        profile = saved['profiles']['tv']
        self.assertEqual(profile['playlist'], ['queue'])
        self.assertEqual(profile['durations'], {'queue': 30})
        self.assertEqual(profile['schedule'], [{'start': '09:00', 'end': '10:00', 'screen': 'queue'}])

    def test_playlist_with_only_the_retired_screen_falls_back_to_default(self):
        saved = layout.normalize_layout({'tv': {'playlist': ['recorded_flow']}})['tv']
        self.assertEqual(saved['playlist'], list(layout.DEFAULT_TV_SECTIONS))

    def test_new_selection_of_retired_screen_is_not_offered(self):
        self.assertNotIn('recorded_flow', layout.TV_SECTIONS)


class RetiredBlock(unittest.TestCase):
    def test_saved_page_content_ignores_recorded_flow(self):
        saved = page_content.normalize({'geral': {'curve': {'recorded_flow': False, 'forecast': True}}})
        self.assertEqual(saved, {'geral': {'curve': {'forecast': True}}})
        self.assertNotIn('recorded_flow', [block[0] for block in page_content.PAGES['curve'][1]])


if __name__ == '__main__':
    unittest.main()
