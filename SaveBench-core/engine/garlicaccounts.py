# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Opt-in, per-session routing across linked GarlicSaves accounts.

Each member is a Garlic-compatible client keyed by a stable account ID. This
router deliberately does not own or persist credentials; its caller supplies
members from the platform credential store and decides how long the router
lives. With the beta disabled, every operation is a transparent single-call
delegate to the active member.

With the beta enabled, key derivations (`derive`) AND save crypto (`decrypt`,
`encrypt`, `resign`) rotate across linked accounts when the active account
returns a per-account HTTP 429 (`garlic.RateLimited`) or refuses the key
(`garlic.KeyDisabled`, when another account is available). Cooldown tracking
merges both router deadlines and each member's own `limit_left()`.
"""
import math
import threading
import time

import garlic


class GarlicAccountRouter(garlic.Garlic):
    """Route key derivations and save crypto across linked GarlicSaves clients.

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

    @staticmethod
    def _member_left(member):
        """Remaining cooldown seconds reported directly by a member client (e.g. from decrypt/encrypt 429)."""
        if member is None:
            return 0.0
        fn = getattr(member, 'limit_left', None)
        if not callable(fn):
            return 0.0
        try:
            left = fn()
        except Exception:
            return 0.0
        if isinstance(left, bool) or not isinstance(left, (int, float)):
            return 0.0
        return float(left) if math.isfinite(left) and left > 0 else 0.0

    def _remaining_locked(self, account_id, now):
        router_left = max(0.0, self._limited_until.get(account_id, 0.0) - now)
        member_left = self._member_left(self.members.get(account_id))
        return max(router_left, member_left)

    def account_limit_left(self, account_id):
        """Whole seconds remaining on cooldown for one linked account (combining router + member)."""
        with self._lock:
            if account_id not in self.members:
                return 0
            left = self._remaining_locked(account_id, self.clock())
            return max(1, math.ceil(left)) if left > 0 else 0

    def clear_limit(self, account_id=None):
        """Clear router-tracked cooldown(s), e.g. after an account is relinked."""
        with self._lock:
            if account_id is None:
                self._limited_until.clear()
                object.__setattr__(self, '_resume_id', None)
            else:
                self._limited_until.pop(account_id, None)
                if self._resume_id == account_id:
                    object.__setattr__(self, '_resume_id', None)

    def _account_refused_locked(self, account_id):
        member = self.members.get(account_id)
        fn = getattr(member, 'refused', None)
        if not callable(fn):
            return False
        try:
            return bool(fn())
        except Exception:
            return False

    def _raise_all_limited_locked(self, now):
        # Collect effective deadlines across both router-recorded 429s and member-level 429s.
        # Include zero/expired deadlines recorded on this call so Retry-After: 0 stays a
        # RateLimited result instead of turning into NotSignedIn.
        deadlines = []
        for account_id in self.members:
            if account_id in self._limited_until:
                until = max(self._limited_until[account_id], now + self._member_left(self.members[account_id]))
                deadlines.append((until, account_id))
            else:
                mleft = self._member_left(self.members[account_id])
                if mleft > 0:
                    deadlines.append((now + mleft, account_id))
        if not deadlines:
            raise garlic.NotSignedIn()
        earliest, account_id = min(deadlines)
        object.__setattr__(self, '_resume_id', account_id)
        seconds = max(0, math.ceil(earliest - now))
        raise garlic.RateLimited(429, seconds)

    def _next_available_locked(self, start_id, include_start, attempted, now, skip_refused=False):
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
            if skip_refused and self._account_refused_locked(account_id):
                continue
            if self._remaining_locked(account_id, now) <= 0:
                return account_id
        return None

    def _call_with_rotation(self, method_name, *args, rotate_on_refused=False, **kwargs):
        """Invoke `method_name` on linked accounts, rotating on RateLimited (and optionally KeyDisabled)."""
        with self._lock:
            if not self._enabled:
                disabled_member = self._member_locked()
            else:
                disabled_member = None
                start_id = self._resume_id if self._resume_id in self.members else self._active_id
                object.__setattr__(self, '_resume_id', None)
        if disabled_member is not None:
            return getattr(disabled_member, method_name)(*args, **kwargs)
        if not self.members:
            raise garlic.NotSignedIn()

        attempted = set()
        include_start = True
        last_refused = None
        last_limited = None
        while True:
            with self._lock:
                now = self.clock()
                account_id = self._next_available_locked(
                    start_id, include_start, attempted, now, skip_refused=rotate_on_refused,
                )
                if account_id is None and rotate_on_refused:
                    # Try un-attempted refused members only if we haven't tried anything else.
                    account_id = self._next_available_locked(
                        start_id, include_start, attempted, now, skip_refused=False,
                    )
                if account_id is None:
                    if last_limited is not None or any(
                        self._remaining_locked(aid, now) > 0 or aid in self._limited_until
                        for aid in self.members
                    ):
                        self._raise_all_limited_locked(now)
                    if last_refused is not None:
                        raise last_refused
                    raise garlic.NotSignedIn()
                attempted.add(account_id)
                changed = self._set_active_locked(account_id)
                member = self.members[account_id]
            if changed and self.on_active is not None:
                self.on_active(account_id)
            try:
                result = getattr(member, method_name)(*args, **kwargs)
            except Exception as error:
                if isinstance(error, garlic.RateLimited):
                    last_limited = error
                    with self._lock:
                        self._limited_until[account_id] = self.clock() + self._retry_seconds(error)
                    start_id, include_start = account_id, False
                    continue
                if rotate_on_refused and isinstance(error, garlic.KeyDisabled):
                    last_refused = error
                    start_id, include_start = account_id, False
                    continue
                raise
            else:
                with self._lock:
                    if self._remaining_locked(account_id, self.clock()) <= 0:
                        self._limited_until.pop(account_id, None)
                        changed = self._set_active_locked(account_id)
                    else:
                        changed = False
                if changed and self.on_active is not None:
                    self.on_active(account_id)
                return result

    def derive(self, *args, **kwargs):
        """Derive transfer keys, rotating on RateLimited or KeyDisabled when another linked account exists."""
        return self._call_with_rotation('derive', *args, rotate_on_refused=True, **kwargs)

    def decrypt(self, *args, **kwargs):
        """Decrypt a save image, rotating across linked accounts on RateLimited or KeyDisabled."""
        return self._call_with_rotation('decrypt', *args, rotate_on_refused=True, **kwargs)

    def encrypt(self, *args, **kwargs):
        """Encrypt a save workspace, rotating across linked accounts on RateLimited or KeyDisabled."""
        return self._call_with_rotation('encrypt', *args, rotate_on_refused=True, **kwargs)

    def resign(self, *args, **kwargs):
        """Re-sign a save image, rotating across linked accounts on RateLimited or KeyDisabled."""
        return self._call_with_rotation('resign', *args, rotate_on_refused=True, **kwargs)

    def limited(self):
        """Whether no linked account can currently accept a request."""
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
