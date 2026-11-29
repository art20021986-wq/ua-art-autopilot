"""Save a Japanese car draft into the CRM (JAPAN-SHEET-001, owner 2026-11-29).

One job: the owner's checked draft (ua_japan_draft) -> a new unpublished CRM card through the CRM's own paths only:
photo_card.create_card (the same create path as «Создать новое объявление» by VIN: duplicate check by VIN/chassis
number, card number, journal), the CRM vocabulary of ai_fast_schema, db.update_card_field for the description,
ua_car_country.set_country (Japan), and the CRM's own durable photo queue of cars_ui (_v165_spool_enqueue +
_v165_spool_drain: the same path as a photo sent to an open card). No Telegram here; nothing is published.
"""
import logging

log = logging.getLogger(__name__)


class Exists(Exception):
    def __init__(self, card_id, number):
        super().__init__(number)
        self.card_id, self.number = card_id, number


def _normalised(card):
    """Card fields in the CRM vocabulary; the chassis number is kept as the owner sees it."""
    import ai_fast_schema as fast
    import ai_filter
    clean = fast.clean_car(fast.parsed_from_data(dict(card)), ai_filter, '')
    data = {key: value for key, value in clean.items() if key in card and value not in (None, '')}
    data.update({key: value for key, value in card.items() if key not in data})
    data['vin'] = card['vin']
    return data


def save(draft, actor):
    """Draft -> (card id, card number). Raises Exists when a card with this VIN/chassis number is already there."""
    import ai_filter
    import db
    import photo_card
    import ua_car_country
    import ua_japan_draft
    data = _normalised(draft['card'])
    existing = ai_filter.find_by_vin(data['vin'])
    if existing:
        raise Exists(existing['id'], existing.get('auto_number') or '#%d' % existing['id'])
    _, _, card_id = photo_card.create_card(data, actor, None)
    if not card_id:
        raise RuntimeError('CARD_NOT_CREATED')
    ua_car_country.set_country(card_id, ua_car_country.JAPAN, actor)
    text = ua_japan_draft.description(draft)
    if text:
        db.update_card_field('cars', int(card_id), 'condition_text', text, actor)
    card = db.get_card('cars', int(card_id)) or {}
    return card_id, card.get('auto_number') or '#%d' % card_id


def add_photos(card_id, items, actor):
    """[(file_id, unique_id, message_id)] -> number of photos accepted by the CRM's photo queue (then drained)."""
    import cars_ui
    accepted = 0
    for file_id, unique_id, message_id in items:
        answer = cars_ui._v165_spool_enqueue(card_id, 'photos', file_id, actor, tag='', unique_id=unique_id,
                                             message_id=message_id)
        accepted += answer.get('state') == 'accepted'
    result = cars_ui._v165_spool_drain()
    if result.get('error'):
        log.warning('Japanese card photos: drain error card=%s', card_id)
    return accepted
