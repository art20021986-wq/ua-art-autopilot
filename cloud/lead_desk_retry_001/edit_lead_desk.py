"""ua_lead_desk.py: a passing outage of the order storage no longer shows the staff a traceback (LEAD-DESK-ERR-001,
owner «Да» 2027-01-02). Reads of the order storage are repeated up to RETRIES times; if the storage is still
unavailable the staff get a plain message with «Обновить», which repeats the same tap. Writes are never repeated."""
NAME = 'ua_lead_desk.py'
EDITS = (
    ('REMIND_HOURS = range(9, 20)  # Kyiv time: no messages at night\n',
     'REMIND_HOURS = range(9, 20)  # Kyiv time: no messages at night\n'
     '# LEAD-DESK-ERR-001: a read of the order storage is repeated on a passing outage, then a plain message.\n'
     'RETRIES = 3\n'
     "UNAVAILABLE_TEXT = 'Заявки временно не загрузились — нажмите «Обновить».'\n"
     '\n'
     '\n'
     'def unavailable(error):\n'
     '    """The order package\'s StorageUnavailable, matched by name: the desk imports the package lazily."""\n'
     "    return type(error).__name__ == 'StorageUnavailable'\n"),
    ('    # --- handlers ------------------------------------------------------------------------------------------\n',
     '    async def _read(self, func, *args):\n'
     '        """A read through the order storage, repeated on a passing outage (never used for a write)."""\n'
     '        for attempt in range(RETRIES):\n'
     '            try:\n'
     '                return await asyncio.to_thread(func, *args)\n'
     '            except Exception as error:\n'
     '                if not unavailable(error) or attempt == RETRIES - 1:\n'
     '                    raise\n'
     "                log.warning('lead desk: order storage unavailable, retry %d', attempt + 1)\n"
     '                await asyncio.sleep(1 + attempt)\n'
     '\n'
     '    # --- handlers ------------------------------------------------------------------------------------------\n'),
    ('                screen = await asyncio.to_thread(self.detail, key)\n',
     '                screen = await self._read(self.detail, key)\n'),
    ('                lead = await asyncio.to_thread(self.sources.get, rest)\n',
     '                lead = await self._read(self.sources.get, rest)\n'),
    ('                screen = await asyncio.to_thread(self.detail, rest)\n',
     '                screen = await self._read(self.detail, rest)\n'),
    ('                screen = await asyncio.to_thread(self.screen, action, rest)\n',
     '                screen = await self._read(self.screen, action, rest)\n'),
    ("        except (LookupError, ValueError):\n"
     "            screen = {'text': 'Лид не найден', 'buttons': [[('К папкам', 'ld:home')]]}\n"
     "        await self._show(query, screen)\n",
     "        except (LookupError, ValueError):\n"
     "            screen = {'text': 'Лид не найден', 'buttons': [[('К папкам', 'ld:home')]]}\n"
     "        except Exception as error:\n"
     "            if not unavailable(error):\n"
     "                raise\n"
     "            log.warning('lead desk: order storage unavailable after %d tries (%s)', RETRIES, action)\n"
     "            screen = {'text': UNAVAILABLE_TEXT, 'buttons': [[('Обновить', query.data)]]}\n"
     "        await self._show(query, screen)\n"),
)
