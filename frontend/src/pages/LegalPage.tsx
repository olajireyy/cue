import { useEffect } from 'react';
import { Link } from 'react-router-dom';

const contact = <a href="mailto:cue.mails.cue@gmail.com" className="break-all font-semibold text-teal-800 underline">cue.mails.cue@gmail.com</a>;

const privacy = [
  { title: 'Who operates Cue', body: <>Cue is operated by Jibril Olajuwon Olajire. For privacy questions, access or correction requests, or account deletion, contact {contact}.</> },
  { title: 'Information Cue handles', body: <>Cue stores your registration details, password hash, preferences, detection rules, events and reminders. Depending on the sources and devices you connect, it also handles email addresses, senders, subjects, message text, timestamps, provider message identifiers, WhatsApp connection/session data, contact names you provide, and notification subscriptions or device tokens. Operational logs can contain request information such as IP addresses and error details.</> },
  { title: 'Gmail access and use', body: <>Connecting Gmail authorizes read-only access through Google. Cue uses that access to retrieve eligible messages and detect events, meeting details and reminders using your rules. Message content is processed on Cue’s server, including content that may ultimately be rejected by those rules. Accepted messages and event evidence may be saved; scan receipts record message identifiers to avoid repeated processing. Cue stores encrypted OAuth tokens to continue scanning while you are away. It does not receive your Google password or use Gmail access to send, modify or delete your mail.</> },
  { title: 'Other connected sources', body: <>If you connect another email account through IMAP, Cue stores its connection details and encrypted credentials. A linked WhatsApp connection processes messages for event detection and may store encrypted session material for reconnection. Text you paste into Cue is processed for the same event and reminder features.</> },
  { title: 'How information is used and shared', body: <>Information is used to run your account, detect and display events, synchronize your devices, deliver reminders, maintain security and troubleshoot the service. Hosting and database providers process data for these functions; the current hosted deployment uses Render and Aiven. Notification services, including Firebase, Apple and browser push providers where enabled, process device identifiers and notification payloads. Notifications may include event details and message excerpts, and may appear on a device’s lock screen. Account emails may be delivered through an email delivery provider. Providers may process data outside your country.</> },
  { title: 'Google API Limited Use', body: <>Cue’s use and transfer of information received from Google APIs will adhere to the <a href="https://developers.google.com/terms/api-services-user-data-policy" className="text-teal-800 underline">Google API Services User Data Policy</a>, including the Limited Use requirements. Google user data is not sold, used for advertising, or used to train generalized AI models. Transfers are limited to providing or improving the user-facing features, security, applicable legal requirements, or other transfers permitted by that policy. Human access to Google user data is limited to the circumstances allowed by the policy, such as your consent to examine specific information for support or necessary security and legal purposes.</> },
  { title: 'Storage and security', body: <>Cue uses account access controls and application-level encryption for stored credentials, message bodies and event excerpts. This is not end-to-end encryption: the server can decrypt information needed to operate the service, and not every metadata field is encrypted by the application. No system can guarantee absolute security. Essential session cookies and local device storage support sign-in, preferences, saved schedules and synchronization.</> },
  { title: 'Retention and your controls', body: <>Saved records remain until removed through Cue or a deletion request is completed; Cue does not promise automatic deletion after a fixed number of days. Removing a linked email account removes its stored credentials but does not automatically erase previously saved events or messages. Clear history removes message history while keeping events and alarms. Reset all data removes messages, meetings, alarms and Gmail scan receipts, but does not delete your Cue login or disconnect every source. Disconnect sources before resetting if you want to stop new collection. You can also revoke Cue’s Google access in <a href="https://myaccount.google.com/connections" className="text-teal-800 underline">your Google Account connections</a>.</> },
  { title: 'Deletion requests and retained copies', body: <>For complete account deletion or help accessing or correcting your data, email {contact} from your registered address. We may need to verify ownership before acting. Backups, logs and disconnected device copies can have separate retention; a deletion in the live app does not instantly erase every copy. Ask us about any remaining copies. If you used Cue before its database change, older records may remain in the previous Neon database pending recovery or deletion, separately from your current Aiven account.</> },
  { title: 'Policy changes', body: <>Updates will be posted here with a revised date. Material changes to how Google data is used will require appropriate notice and consent before that new use begins. Contact us if you have questions about this policy.</> },
];

const terms = [
  { title: 'About these terms', body: <>These terms govern your use of Cue, operated by Jibril Olajuwon Olajire. By creating an account or using Cue, you agree to these terms. Contact {contact} with questions. Our <Link to="/privacy" className="text-teal-800 underline">Privacy Policy</Link> explains how information is handled.</> },
  { title: 'Your account and permissions', body: <>Provide accurate account information and protect your credentials. Only connect accounts and submit content that you are authorized to use. You remain responsible for your use of Cue and for respecting other people’s privacy and rights. Connected providers control their consent and access requirements; you may revoke access at any time.</> },
  { title: 'What Cue provides', body: <>Cue helps identify events in connected messages and pasted text, organize schedules and deliver reminders. Automated extraction can misunderstand dates, times or context. Review detected events and keep independent reminders for important commitments. Cue is not an emergency, medical or other safety-critical notification service.</> },
  { title: 'Availability and third-party services', body: <>Delivery depends on hosting availability, provider access, network connectivity, device settings and permissions. Notifications can be delayed or missed. Free hosting quotas, maintenance and provider changes may interrupt the service. Cue does not guarantee uninterrupted availability or that every message or event will be detected. Google, WhatsApp and device/platform providers have their own terms; their inclusion does not imply endorsement of Cue.</> },
  { title: 'Acceptable use', body: <>Do not access another person’s account without authorization, bypass access controls, abuse the service, interfere with its operation, or use it for unlawful surveillance, spam or other unlawful activity. Access may be restricted or suspended to address abuse, security issues or legal requirements.</> },
  { title: 'Your content', body: <>You retain your rights in content you provide. You authorize Cue to process, store and transmit that content only as needed to provide the features you use and as described in the Privacy Policy. Connecting a source does not transfer ownership of its messages to Cue.</> },
  { title: 'Charges and changes', body: <>Cue currently offers access without a subscription charge. Network or third-party provider costs remain your responsibility. Any future paid offering will disclose its price and require your agreement before charging you. Features may change or be discontinued; keep copies of information you need.</> },
  { title: 'Ending use and deleting data', body: <>You may stop using Cue, disconnect sources and revoke provider access. To request deletion of your Cue account and associated data, contact {contact}. Removing a source or clearing history is not the same as deleting your account; see the Privacy Policy for the available controls and retained copies.</> },
  { title: 'Responsibility and your rights', body: <>Cue is provided on an as-available basis without a promise that event detection or reminders will be error-free. To the extent permitted by applicable law, the operator is not responsible for losses caused by missed or incorrect reminders, interruptions or third-party failures. Nothing in these terms excludes rights or responsibilities that applicable law does not allow to be excluded.</> },
  { title: 'Updates and contact', body: <>Revised terms will be posted here with an updated date. Material changes will be communicated through the service or available contact channels as appropriate. For support or concerns, email {contact}.</> },
];

export function LegalPage({ kind }: { kind: 'privacy' | 'terms' }) {
  const title = kind === 'privacy' ? 'Privacy Policy' : 'Terms of Service';
  useEffect(() => {
    const previous = document.title;
    document.title = `${title} | Cue`;
    window.scrollTo(0, 0);
    return () => { document.title = previous; };
  }, [title]);
  return (
    <div className="min-h-screen bg-slate-50 px-5 py-10 text-slate-800 sm:py-16">
      <main className="mx-auto max-w-3xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-10">
        <nav aria-label="Legal pages" className="mb-8 flex flex-wrap gap-5 text-sm font-semibold text-teal-800">
          <Link to="/">Cue home</Link><Link to="/privacy">Privacy Policy</Link><Link to="/terms">Terms of Service</Link>
        </nav>
        <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
        <p className="mt-3 text-sm text-slate-500">Last updated: 20 October 2026</p>
        {(kind === 'privacy' ? privacy : terms).map(section => (
          <section key={section.title} className="mt-8">
            <h2 className="text-lg font-bold">{section.title}</h2>
            <p className="mt-2 text-sm leading-7 text-slate-700">{section.body}</p>
          </section>
        ))}
      </main>
    </div>
  );
}
