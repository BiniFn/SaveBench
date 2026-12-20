# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Opt-in, per-session routing across linked GarlicSaves accounts.

Each member is a Garlic-compatible client keyed by a stable account ID. This
router deliberately does not own or persist credentials; its caller supplies
members from the platform credential store and decides how long the router
lives. With the beta disabled, derive() is a transparent one-call delegate.
"""
import math
import threading
import time

import garlic


class GarlicAccountRouter(garlic.Garlic):
    """Route key derivations across account clients after a per-account 429.

    `members` is an insertion-ordered mapping from account ID to a Garlic-like
    client. `active_id` names the account to try first. If `on_active` is
    supplied, it is called with the new account ID whenever routing changes the
    active account (or the caller assigns a different `active_id`). `clock`
    must be monotonic and is injectable so cooldown behavior can be tested.

    This class does not sleep. If every linked account is limited, it raises a
    GarlicSaves-compatible `garlic.RateLimited` with the seconds until the
    earliest account cooldown expires; the caller can then wait without
    blocking its worker thread.
    """

    FALLBACK_RETRY_AFTER = 60.0
    _SHARED = frozenset({'user_agent', 'priority', 'queue_wait', 'stop', 'line', 'line_lane'})
    _INTERNAL = frozenset({
        'members', '_enabled', 'clock', 'on_active', '_active_id',
        '_limited_until', '_resume_id', '_lock', '_patch_restore',
    })

    def __init__(self, members, active_id=None, enabled=False, clock=None, on_active=None):
        ordered = dict(members or {})
        object.__setattr__(self, '_lock', threading.RLock())
        object.__setattr__(self, '_patch_restore', {})
        object.__setattr__(self, 'members', ordered)
        object.__setattr__(self, '_enabled', bool(enabled))
        object.__setattr__(self, 'clock', time.monotonic if clock is None else clock)
        object.__setattr__(self, 'on_active', on_active)
        object.__setattr__(self, '_limited_until', {})
        object.__setattr__(self, '_resume_id', None)
        if active_id is None and ordered:
            active_id = next(iter(ordered))
        if active_id is not None and active_id not in ordered:
            raise ValueError('active_id must name a member')
        object.__setattr__(self, '_active_id', active_id)

    @property
    def active_id(self):
        with self._lock:
            return self._active_id

    @active_id.setter
    def active_id(self, value):
        with self._lock:
            changed = self._set_active_locked(value)
        if changed and self.on_active is not None:
            self.on_active(value)

    @property
    def enabled(self):
        with self._lock:
            return self._enabled

    @enabled.setter
    def enabled(self, value):
        with self._lock:
            object.__setattr__(self, '_enabled', bool(value))

    def _shared_get(self, name):
        return getattr(self._member(), name)

    def _shared_set(self, name, value):
        with self._lock:
            for member in self.members.values():
                setattr(member, name, value)

    @property
    def queue_wait(self):
        return self._shared_get('queue_wait')

    @queue_wait.setter
    def queue_wait(self, value):
        self._shared_set('queue_wait', value)

    @property
    def user_agent(self):
        return self._shared_get('user_agent')

    @user_agent.setter
    def user_agent(self, value):
        self._shared_set('user_agent', value)

    @property
    def priority(self):
        return self._shared_get('priority')

    @priority.setter
    def priority(self, value):
        self._shared_set('priority', value)

    @property
    def stop(self):
        return self._shared_get('stop')

    @stop.setter
    def stop(self, value):
        self._shared_set('stop', value)

    @property
    def line(self):
        return self._shared_get('line')

    @line.setter
    def line(self, value):
        self._shared_set('line', value)

    @property
    def line_lane(self):
        return self._shared_get('line_lane')

    @line_lane.setter
    def line_lane(self, value):
        self._shared_set('line_lane', value)

    def _member_locked(self, account_id=None):
        account_id = self._active_id if account_id is None else account_id
        try:
            return self.members[account_id]
        except (KeyError, TypeError):
            raise garlic.NotSignedIn() from None

    def _member(self, account_id=None):
        with self._lock:
            return self._member_locked(account_id)

    def __getattribute__(self, name):
        if name.startswith('__') or name in object.__getattribute__(self, '_INTERNAL'):
            return object.__getattribute__(self, name)
        if name in object.__getattribute__(self, '__dict__'):
            return object.__getattribute__(self, name)
        # Methods and descriptors declared by the router belong to the stable
        # facade. Garlic's full client API is delegated to the active member so
        # upstream isinstance(Garlic) checks keep working too.
        for base in type(self).__mro__:
            if base is garlic.Garlic:
                break
            if name in base.__dict__:
                return object.__getattribute__(self, name)
        try:
            return getattr(object.__getattribute__(self, '_member')(), name)
        except garlic.NotSignedIn:
            raise AttributeError(name) from None

    def _set_active_locked(self, account_id):
        if account_id is not None and account_id not in self.members:
            raise ValueError('active_id must name a member')
        old = self._active_id
        if account_id == old:
            return
        object.__setattr__(self, '_active_id', account_id)
        object.__setattr__(self, '_resume_id', None)
        return True

    def __getattr__(self, name):
        # Proxy the Garlic surface (key, install_id, SERVICE, status helpers, etc.).
        try:
            member = self._member()
        except garlic.NotSignedIn:
            raise AttributeError(name) from None
        try:
            return getattr(member, name)
        except AttributeError:
            raise AttributeError(name) from None

    def __setattr__(self, name, value):
        if name in self._INTERNAL:
            object.__setattr__(self, name, value)
            return
        if name in self._SHARED:
            previous = self._shared_get(name)
            self._patch_restore[name] = ('shared', previous)
            self._shared_set(name, value)
            return
        if name == 'active_id' or hasattr(type(self), name):
            object.__setattr__(self, name, value)
            return
        member = self._member()
        if name not in self.__dict__ and name not in self._patch_restore:
            own = getattr(member, '__dict__', {})
            self._patch_restore[name] = (name in own, own.get(name))
        setattr(member, name, value)

    def __delattr__(self, name):
        if name in self._SHARED:
            previous = self._patch_restore.pop(name, None)
            if previous is not None and previous[0] == 'shared':
                self._shared_set(name, previous[1])
                return
        if name in self._INTERNAL or hasattr(type(self), name):
            object.__delattr__(self, name)
            return
        member = self._member()
        previous = self._patch_restore.pop(name, None)
        if previous is not None:
            was_local, value = previous
            if was_local:
                setattr(member, name, value)
            elif name in getattr(member, '__dict__', {}):
                delattr(member, name)
            return
        delattr(member, name)

    @staticmethod
    def _is_rate_limited(error):
        return isinstance(error, garlic.RateLimited)

    @classmethod
    def _retry_seconds(cls, error):
        value = getattr(error, 'retry_after', None)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return cls.FALLBACK_RETRY_AFTER
        seconds = float(value)
        if not math.isfinite(seconds) or seconds < 0:
            return cls.FALLBACK_RETRY_AFTER
        return seconds

    def _remaining_locked(self, account_id, now):
        return max(0.0, self._limited_until.get(account_id, 0.0) - now)

    def _raise_all_limited_locked(self, now):
        # Include a zero/expired deadline: every member may have answered 429
        # during this derive call, but Retry-After: 0 means retry next call.
        # That is still a rate-limit result, never a missing-sign-in result.
        deadlines = [(until, account_id) for account_id, until in self._limited_until.items()
                     if account_id in self.members]
        if not deadlines:
            raise garlic.NotSignedIn()
        earliest, account_id = min(deadlines)
        object.__setattr__(self, '_resume_id', account_id)
        seconds = max(0, math.ceil(earliest - now))
        raise garlic.RateLimited(429, seconds)

    def _next_available_locked(self, start_id, include_start, attempted, now):
        ids = list(self.members)
        if not ids:
            return None
        if start_id in self.members:
            start = ids.index(start_id)
            first = 0 if include_start else 1
        else:
            start, first = -1, 1
        for offset in range(first, len(ids) + first):
            account_id = ids[(start + offset) % len(ids)]
            if account_id in attempted:
                continue
            if self._remaining_locked(account_id, now) <= 0:
                return account_id
        return None

    def derive(self, *args, **kwargs):
        """Derive keys, rotating only after a member raises RateLimited.

        With `enabled` false this is intentionally a single direct call, with
        no cooldown bookkeeping, account switching, or callback invocation.
        The routing lock protects state only; it is never held across derive().
        """
        with self._lock:
            if not self._enabled:
                disabled_member = self._member_locked()
            else:
                disabled_member = None
                start_id = self._resume_id if self._resume_id in self.members else self._active_id
                object.__setattr__(self, '_resume_id', None)
        if disabled_member is not None:
            return disabled_member.derive(*args, **kwargs)
        if not self.members:
            raise garlic.NotSignedIn()

        attempted = set()
        include_start = True
        while True:
            with self._lock:
                now = self.clock()
                account_id = self._next_available_locked(start_id, include_start, attempted, now)
                if account_id is None:
                    self._raise_all_limited_locked(now)
                attempted.add(account_id)
                changed = self._set_active_locked(account_id)
                member = self.members[account_id]
            if changed and self.on_active is not None:
                self.on_active(account_id)
            try:
                result = member.derive(*args, **kwargs)       # network I/O is outside the routing lock
            except Exception as error:
                if not isinstance(error, garlic.RateLimited):
                    raise
                with self._lock:
                    self._limited_until[account_id] = self.clock() + self._retry_seconds(error)
                start_id, include_start = account_id, False
            else:
                with self._lock:
                    # Another request may have learned that this account is
                    # limited while this one was in flight.
                    if self._remaining_locked(account_id, self.clock()) <= 0:
                        self._limited_until.pop(account_id, None)
                        changed = self._set_active_locked(account_id)
                    else:
                        changed = False
                if changed and self.on_active is not None:
                    self.on_active(account_id)
                return result

    def limited(self):
        """Whether no linked account can currently accept a key request."""
        with self._lock:
            if not self._enabled:
                member = self._member_locked()
            else:
                if not self.members:
                    return False
                now = self.clock()
                return all(self._remaining_locked(account_id, now) > 0 for account_id in self.members)
        return member.limited()

    def limit_left(self):
        """Seconds until any linked account is available (or zero when one is)."""
        with self._lock:
            if not self._enabled:
                member = self._member_locked()
            else:
                if not self.members:
                    return 0
                now = self.clock()
                left = [self._remaining_locked(account_id, now) for account_id in self.members]
                if not left or min(left) <= 0:
                    return 0
                return max(1, math.ceil(min(left)))
        return member.limit_left()
