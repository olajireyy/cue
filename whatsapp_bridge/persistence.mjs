// Only expose known codes and numeric HTTP statuses, never raw server bodies
// or exception messages that could contain database URLs or credentials.
export function persistenceError(status, body) {
  const code = body?.code === 'session_unreadable' ? 'session_unreadable' : 'persistence_failed';
  return Object.assign(new Error('WhatsApp persistence request failed'), {
    code, status, permanent: status < 500 || code === 'session_unreadable',
  });
}

export function initializationMessage(error, stage) {
  if (error?.code === 'session_unreadable') {
    return 'Cue cannot read the saved WhatsApp connection. Restore the original CUE_CREDENTIAL_KEY, or choose Forget saved connection and link again.';
  }
  if (stage === 'restore') {
    return 'Could not load the saved WhatsApp connection. Check the database connection, migrations, and service logs, then retry.';
  }
  return 'Could not start the WhatsApp connection. Check the Node dependencies and service logs, then retry.';
}
