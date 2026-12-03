const clock = new Intl.DateTimeFormat('nl-NL', { hour: '2-digit', minute: '2-digit' });
const thisYear = new Intl.DateTimeFormat('nl-NL', { weekday: 'short', day: 'numeric', month: 'short' });
const otherYear = new Intl.DateTimeFormat('nl-NL', { day: 'numeric', month: 'short', year: 'numeric' });

export function day(time) {
  const date = new Date(time);
  const now = new Date();
  if (date.toDateString() === now.toDateString()) return 'vandaag';
  return (date.getFullYear() === now.getFullYear() ? thisYear : otherYear).format(date);
}

export function moment(time) {
  return `${day(time)} ${clock.format(time)}`;
}
