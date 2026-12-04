#
# Conditional build:
%bcond_without	tests	# lint of the generated configuration

Summary:	SpamAssassin plugin for Spamhaus Data Query Service (DQS)
Summary(pl.UTF-8):	Wtyczka SpamAssassina do usługi Spamhaus Data Query Service (DQS)
Name:		spamassassin-plugin-dqs
Version:	1.5.1
Release:	1
License:	Apache v2.0
Group:		Applications/Mail
Source0:	https://github.com/spamhaus/spamassassin-dqs/archive/v%{version}/spamassassin-dqs-%{version}.tar.gz
# Source0-md5:	3d8a3a98655d2e5b100287672c9ca71d
Source1:	%{name}-README.PLD
Patch0:		%{name}-loadplugin.patch
Patch1:		%{name}-key-leak.patch
Patch2:		%{name}-hbltest.patch
URL:		https://github.com/spamhaus/spamassassin-dqs
BuildRequires:	rpm-perlprov
%if %{with tests}
BuildRequires:	perl-Mail-SpamAssassin >= 4.0
BuildRequires:	perl-Net-DNS
%endif
Requires:	perl-Mail-SpamAssassin >= 4.0
Suggests:	bind-utils
BuildArch:	noarch
BuildRoot:	%{tmpdir}/%{name}-%{version}-root-%(id -u -n)

%description
Spamhaus Data Query Service (DQS) plugin and rules for SpamAssassin.
They check sending IP addresses, HELO/EHLO names, the From, Reply-To
and Return-Path domains, and the addresses and domains found in the
message body against the Spamhaus blocklists (ZEN, DBL, ZRD and, with
a paid key, HBL).

DQS is free under the same terms as the Spamhaus public mirrors, but
needs a registered DQS key. The rules stay inactive until they are
copied with the key into the SpamAssassin configuration, see
README.PLD.

%description -l pl.UTF-8
Wtyczka i reguły SpamAssassina do usługi Spamhaus Data Query Service
(DQS). Sprawdzają adresy IP nadawców, nazwy HELO/EHLO, domeny z
nagłówków From, Reply-To i Return-Path oraz adresy i domeny z treści
wiadomości na listach blokujących Spamhaus (ZEN, DBL, ZRD, a z płatnym
kluczem także HBL).

Usługa DQS jest bezpłatna na tych samych warunkach co publiczne
serwery lustrzane Spamhaus, ale wymaga zarejestrowanego klucza DQS.
Reguły pozostają nieaktywne, dopóki nie zostaną skopiowane wraz z
kluczem do konfiguracji SpamAssassina, zob. README.PLD.

%prep
%setup -q -n spamassassin-dqs-%{version}
%patch -P0 -p1
%patch -P1 -p1
%patch -P2 -p1
cp -p %{SOURCE1} README.PLD

%install
rm -rf $RPM_BUILD_ROOT
install -d $RPM_BUILD_ROOT{%{_bindir},%{_datadir}/%{name},%{perl_vendorlib}/Mail/SpamAssassin/Plugin}

cp -p 4.0.0+/SH.pm $RPM_BUILD_ROOT%{perl_vendorlib}/Mail/SpamAssassin/Plugin
cp -p 4.0.0+/sh.pre 4.0.0+/sh*.cf $RPM_BUILD_ROOT%{_datadir}/%{name}
install -p 4.0.0+/hbltest.sh $RPM_BUILD_ROOT%{_bindir}/spamassassin-dqs-hbltest

%if %{with tests}
# the site config as README.PLD makes it, without and with HBL
tpl=$RPM_BUILD_ROOT%{_datadir}/%{name}
dqs_rules() {
	echo "s/your_DQS_key/0123456789abcdefghijklmnop/g" | sed -f - $tpl/$1 > $2/$1
}
rm -rf test
install -d test/nohbl
cp -p %{_sysconfdir}/mail/spamassassin/*.pre test/nohbl
# own cp: one cp fails on a builder sh.pre from an enabled DQS, copied twice
cp -p $tpl/sh.pre $tpl/sh_scores.cf test/nohbl
dqs_rules sh.cf test/nohbl
cp -a test/nohbl test/hbl
cp -p $tpl/sh_hbl_scores.cf test/hbl
dqs_rules sh_hbl.cf test/hbl
# check_rbl logs the queried zone, with the key, for a rule without __
if grep -E '^\s*header\s+[A-Z]\S*\s+eval:check_rbl\(.*dq\.spamhaus\.net' test/hbl/sh*.cf; then
	exit 1
fi
for d in nohbl hbl; do
	PERL5LIB=$RPM_BUILD_ROOT%{perl_vendorlib} perl -MMail::SpamAssassin -e '
		my $sa = Mail::SpamAssassin->new({
			site_rules_filename => $ARGV[0],
			rules_filename => "%{_datadir}/spamassassin",
			userprefs_filename => "/dev/null",
			dont_copy_prefs => 1,
			local_tests_only => 1,
			require_rules => 1,
		});
		exit($sa->lint_rules() ? 1 : 0);
	' test/$d
done
PERL5LIB=$RPM_BUILD_ROOT%{perl_vendorlib} perl -MMail::SpamAssassin -e '
	my $sa = Mail::SpamAssassin->new({
		site_rules_filename => $ARGV[0],
		rules_filename => "%{_datadir}/spamassassin",
		userprefs_filename => "/dev/null",
		dont_copy_prefs => 1,
		local_tests_only => 1,
	});
	$sa->init(1);
	my $pms = Mail::SpamAssassin::PerMsgStatus->new($sa, $sa->parse("\n"));
	$pms->{dnsuri}{"dns:4.3.2.1.0123456789abcdefghijklmnop.zen.dq.spamhaus.net"}{"127.0.0.4"} = 1;
	$pms->{dnsuri}{"dns:4.3.2.1.list.example.org"}{"127.0.0.2"} = 1;
	$pms->{dnsuri}{"dns:4.3.2.1.x.zen.dq.spamhaus.net.example.org"}{"127.0.0.3"} = 1;
	$pms->rbl_finish();
	$sa->call_plugins("check_post_dnsbl", { permsgstatus => $pms });
	my $rbl = $pms->get_tag("RBL");
	print "$rbl\n";
	exit 1 if $rbl =~ /0123456789abcdefghijklmnop/;
	exit 1 if $rbl !~ /<dns:4\.3\.2\.1\.DQS_KEY\.zen\.dq\.spamhaus\.net> \[127\.0\.0\.4\]/;
	exit 1 if $rbl !~ /<dns:4\.3\.2\.1\.list\.example\.org> \[127\.0\.0\.2\]/;
	exit 1 if $rbl !~ /<dns:4\.3\.2\.1\.x\.zen\.dq\.spamhaus\.net\.example\.org> \[127\.0\.0\.3\]/;
' test/hbl
%endif

%clean
rm -rf $RPM_BUILD_ROOT

%files
%defattr(644,root,root,755)
%doc Changelog.md LICENSE NOTICE README.PLD README.md
%attr(755,root,root) %{_bindir}/spamassassin-dqs-hbltest
%{_datadir}/%{name}
%{perl_vendorlib}/Mail/SpamAssassin/Plugin/SH.pm
