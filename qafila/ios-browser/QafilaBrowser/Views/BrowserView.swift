import SwiftUI
import UIKit

/// Écran principal (refait le 03/12/2026, demande de Félix : moins de bugs, plus fluide, façon Safari).
///
/// Principes de cette version :
/// - la page occupe tout l'écran avec des marges FIXES (elles ne changent jamais pendant le défilement : plus de
///   saccades ni de page qui saute quand la barre se réduit) ;
/// - une seule barre en verre en bas, composée d'éléments natifs : le menu ⋯ est un `Menu` SwiftUI (le menu natif
///   d'iOS, qui sort du bouton avec l'animation du système) ;
/// - en haut, la couleur de fond de la page se fond doucement sous l'heure (comme Safari), sans flou gris ;
/// - animations courtes et douces du système (`.smooth`), une seule animation par changement d'état.
struct BrowserView: View {
    @EnvironmentObject var store: BrowserStore
    @Environment(\.colorScheme) private var scheme
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var editor = AddressEditModel()
    /// Distance de défilement cumulée dans un même sens (sans redessin).
    @State private var scrollRun = ValueBox()
    @State private var showBraveMenu = false
    @State private var showShields = false

    private var s: Settings { store.settings }
    private var ui: CGFloat { s.ui }
    private var brave: Bool { s.browserInterface == .brave }
    private var compact: Bool { !brave && store.barsHidden && !store.isEditingAddress }
    /// Hauteur de la barre Safari déployée (fixe : la page garde toujours la même marge en bas).
    private var barHeight: CGFloat { 50 * ui }
    /// Brave : barre d'adresse en haut et barre d'outils en bas, opaques.
    private var braveTopHeight: CGFloat { 52 * ui }
    private var braveBottomHeight: CGFloat { 50 * ui }

    var body: some View {
        GeometryReader { geo in
            let safe = geo.safeAreaInsets
            ZStack(alignment: .bottom) {
                web(safe)
                if brave {
                    braveChrome(safe)
                } else {
                    Observing(store.tabManager) { topFade(safe) }
                }
                if store.isEditingAddress {
                    Color.black.opacity(0.001).ignoresSafeArea()
                        .onTapGesture { store.isEditingAddress = false; editor.reset() }
                }
                if brave {
                    VStack(spacing: 8) {
                        if store.isEditingAddress {
                            SuggestionsPanel(editor: editor).padding(.horizontal, 10)
                                .transition(.opacity)
                            Spacer()
                        } else {
                            Spacer()
                            if let offer = store.passwordOffer, offer.tabID == store.selectedTabID {
                                PasswordOfferBar(offer: offer).padding(.horizontal, 14).transition(.opacity.combined(with: .move(edge: .bottom)))
                            }
                        }
                    }
                    .padding(.top, safe.top + braveTopHeight + 6)
                    .padding(.bottom, braveBottomHeight + safe.bottom + 8)
                    .ignoresSafeArea(.container, edges: .bottom)
                } else {
                    VStack(spacing: 8) {
                        if let offer = store.passwordOffer, offer.tabID == store.selectedTabID, !store.isEditingAddress {
                            PasswordOfferBar(offer: offer)
                                .padding(.horizontal, 14)
                                .transition(.opacity.combined(with: .move(edge: .bottom)))
                        }
                        if store.isEditingAddress {
                            SuggestionsPanel(editor: editor)
                                .padding(.horizontal, 12)
                                .transition(.opacity.combined(with: .move(edge: .bottom)))
                        }
                        Observing(store.tabManager) { safariBar }
                            .padding(.horizontal, 12)
                            .padding(.bottom, store.isEditingAddress ? 8 : max(safe.bottom - 12, 8))
                    }
                }
                if let t = store.toast { toast(t) }
            }
            .ignoresSafeArea(.container, edges: .bottom)
        }
        .animation(.smooth(duration: 0.28), value: compact)
        .animation(.smooth(duration: 0.25), value: store.isEditingAddress)
        .animation(.smooth(duration: 0.25), value: store.toast)
        .animation(.smooth(duration: 0.25), value: store.passwordOffer)
        // Favoris ou dossiers modifiés : les pages de démarrage ouvertes suivent.
        .onChange(of: store.bookmarks) { _, _ in store.tabManager.refreshStartPagesSoon() }
        .onChange(of: store.folders) { _, _ in store.tabManager.refreshStartPagesSoon() }
        .fullScreenCover(isPresented: $store.showTabs) { TabsView().environmentObject(store) }
        .sheet(isPresented: $store.showSettings, onDismiss: { store.settingsRoute = nil }) { SettingsView().environmentObject(store) }
        .sheet(isPresented: $store.showBookmarks) { BookmarksView().environmentObject(store) }
        .sheet(isPresented: $store.showHistory) { HistoryView().environmentObject(store) }
        .sheet(isPresented: $store.showPasswords) { PasswordsView().environmentObject(store) }
        .sheet(isPresented: $showBraveMenu) {
            BraveMenuSheet(run: { a in showBraveMenu = false; DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) { store.perform(a) } },
                           passwords: { showBraveMenu = false; DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) { store.showPasswords = true } })
                .environmentObject(store)
                .presentationDetents([.medium, .large])
                .presentationDragIndicator(.visible)
        }
        .sheet(isPresented: $showShields) {
            ShieldsSheet().environmentObject(store)
                .presentationDetents([.height(300)])
                .presentationDragIndicator(.visible)
        }
        .onChange(of: store.selectedTabID) { _, id in
            store.siteThemeColor = nil; store.barsHidden = false; store.showMenu = false
            if let id { store.tabManager.updatePageColor(store.tabManager.webView(for: id)) }
        }
        .onChange(of: store.showMenu) { _, v in
            // Action « menu » (raccourcis) : ouvre le menu de l'interface Brave ; le menu Safari est le menu natif.
            if v { store.showMenu = false; if brave { showBraveMenu = true } }
        }
        // Fin de la saisie d'adresse : le clavier se ferme toujours (même si la recherche a été lancée autrement).
        .onChange(of: store.isEditingAddress) { _, v in
            if !v { UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil) }
        }
        .onAppear { store.isDarkScheme = scheme == .dark }
        .onChange(of: scheme) { _, v in store.isDarkScheme = v == .dark }
        .onChange(of: scenePhase) { _, p in if p == .active { store.closeExpiredTabs(); store.syncAppIcon() } }
        .onChange(of: s) { old, new in applyChanges(old, new) }
    }

    // MARK: Page

    private func web(_ safe: EdgeInsets) -> some View {
        Group {
            if let tab = store.selectedTab {
                WebContainer(tabID: tab.id,
                             topInset: brave ? safe.top + braveTopHeight : safe.top,
                             bottomInset: brave ? braveBottomHeight + safe.bottom : barHeight + max(safe.bottom - 12, 8) + 6,
                             onScroll: handleScroll)
                    .id(tab.id)
            }
        }
        .ignoresSafeArea()
    }

    /// Haut de l'écran : la couleur de fond de la page (lue par WebKit) se fond sous l'heure, comme Safari.
    private func topFade(_ safe: EdgeInsets) -> some View {
        let c = Color(store.tabManager.pageColor ?? UIColor.systemBackground)
        return LinearGradient(stops: [.init(color: c, location: 0), .init(color: c, location: 0.55),
                                      .init(color: c.opacity(0.75), location: 0.75), .init(color: c.opacity(0), location: 1)],
                              startPoint: .top, endPoint: .bottom)
            .frame(height: safe.top + 14)
            .frame(maxHeight: .infinity, alignment: .top)
            .ignoresSafeArea()
            .allowsHitTesting(false)
            .animation(.easeOut(duration: 0.2), value: store.tabManager.pageColor)
    }

    // MARK: Interface Safari (iOS 26) : bouton retour rond, adresse en capsule, bouton ⋯ rond, en verre

    @ViewBuilder private var safariBar: some View {
        if store.isEditingAddress {
            AddressEditorRow(editor: editor)
                .padding(.horizontal, 10)
                .frame(height: barHeight + 2)
                .glassCapsule()
        } else if compact {
            // Défilement vers le bas : petite pastille avec le nom du site (toucher = barre complète).
            Button { store.barsHidden = false } label: {
                Text(domain).font(.system(size: 13 * ui, weight: .semibold)).lineLimit(1)
                    .padding(.horizontal, 16).frame(height: 30 * ui)
            }
            .buttonStyle(.plain)
            .glassCapsule()
            .transition(.opacity.combined(with: .scale(scale: 0.9, anchor: .bottom)))
        } else {
            GlassGroup {
                HStack(spacing: 8) {
                    barButton(.back, enabled: canBack) { store.perform(.back) }
                        .frame(width: barHeight, height: barHeight)
                        .glassCircle()
                    safariAddress
                        .frame(height: barHeight)
                        .glassCapsule()
                    safariMenu
                        .frame(width: barHeight, height: barHeight)
                        .glassCircle()
                }
            }
            .transition(.opacity.combined(with: .scale(scale: 0.96, anchor: .bottom)))
        }
    }

    private var canBack: Bool {
        guard let t = store.selectedTab else { return false }
        return store.tabManager.navState[t.id]?.back == true || store.tabManager.openers[t.id] != nil
    }
    private var canForward: Bool {
        guard let t = store.selectedTab else { return false }
        return store.tabManager.navState[t.id]?.forward == true
    }

    private var domain: String {
        guard let u = store.selectedTab?.url else { return L("Rechercher ou saisir une adresse") }
        return AddressCard.shortURL(u)
    }

    private func beginEditing() {
        editor.text = store.selectedTab?.url?.absoluteString ?? ""
        store.isEditingAddress = true
    }

    /// Adresse Safari : nom du site centré, recharger à droite.
    private var safariAddress: some View {
        HStack(spacing: 0) {
            Color.clear.frame(width: 36 * ui)
            Button(action: beginEditing) {
                HStack(spacing: 5) {
                    if store.selectedTab?.isPrivate == true { Image(systemName: "hand.raised.fill").font(.system(size: 12 * ui)) }
                    Text(domain)
                        .font(.system(size: 16 * ui, weight: store.selectedTab?.url == nil ? .regular : .medium))
                        .foregroundStyle(store.selectedTab?.url == nil ? .secondary : .primary)
                        .lineLimit(1)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            if store.selectedTab?.url != nil {
                Button { store.perform(.reload) } label: {
                    ReloadGlyph(load: store.tabManager.loadState, size: 15 * ui, weight: .medium, tint: nil)
                        .frame(width: 36 * ui, height: barHeight)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            } else {
                Color.clear.frame(width: 36 * ui)
            }
        }
        .frame(maxWidth: .infinity)
    }

    private func barButton(_ a: ToolbarAction, enabled: Bool = true, size: CGFloat = 19, run: @escaping () -> Void) -> some View {
        Button(action: run) {
            ActionGlyph(tabManager: store.tabManager, action: a, size: size * ui)
                .frame(minWidth: 44 * ui, minHeight: 44 * ui)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(!enabled)
        .opacity(enabled ? 1 : 0.35)
        .accessibilityLabel(a.label)
    }

    /// Menu ⋯ de Safari : menu natif d'iOS (rangée d'icônes en haut, puis sections).
    private var safariMenu: some View {
        Menu {
            ControlGroup {
                menuItem(.share); menuItem(.addBookmark); menuItem(.newTab); menuItem(.tabs)
            }
            Section { menuItem(.bookmarks); menuItem(.history); menuItem(.passwords) }
            Section {
                if canForward { menuItem(.forward) }
                menuItem(.find); menuItem(.reader); menuItem(.translate); menuItem(.desktopSite)
            }
            Section { menuItem(.newPrivateTab); menuItem(.settings) }
            Section { menuItem(.closeTab) }
        } label: {
            Image(systemName: "ellipsis")
                .font(.system(size: 19 * ui, weight: .medium))
                .foregroundStyle(.primary)
                .frame(width: barHeight, height: barHeight)
                .contentShape(Rectangle())
        }
        .menuOrder(.fixed)
        .accessibilityLabel(L("Menu"))
    }

    @ViewBuilder private func menuItem(_ a: MenuEntry) -> some View {
        Button(role: a == .closeTab ? ButtonRole.destructive : nil) {
            // Laisser le menu se refermer avant d'ouvrir une feuille ou une saisie (évite les animations qui se chevauchent).
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) { run(a) }
        } label: {
            Label(a.label(store), systemImage: a.symbol(store))
        }
    }

    private func run(_ a: MenuEntry) {
        if a == .passwords { store.showPasswords = true } else if let t = a.action { store.perform(t) }
    }

    // MARK: Interface Brave : adresse en haut avec le bouclier, barre d'outils en bas

    private func braveChrome(_ safe: EdgeInsets) -> some View {
        VStack(spacing: 0) {
            // Haut
            VStack(spacing: 0) {
                Color.clear.frame(height: safe.top)
                HStack(spacing: 10) {
                    if store.isEditingAddress {
                        AddressEditorRow(editor: editor)
                    } else {
                        braveAddress
                        Button { showShields = true } label: {
                            Image(systemName: store.isBlockerActive(for: store.selectedTab?.url) ? "shield.lefthalf.filled" : "shield.slash")
                                .font(.system(size: 21 * ui, weight: .medium))
                                .foregroundStyle(store.isBlockerActive(for: store.selectedTab?.url) ? Color.braveOrange : Color.secondary)
                                .frame(width: 40 * ui, height: 44 * ui)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel(L("Boucliers"))
                    }
                }
                .padding(.horizontal, 12)
                .frame(height: braveTopHeight)
            }
            .background(Color(.systemBackground))
            .overlay(alignment: .bottom) { Divider() }
            .overlay(alignment: .bottom) { Observing(store.tabManager) { BraveProgress() } }
            Spacer(minLength: 0)
            // Bas
            if !store.isEditingAddress {
                VStack(spacing: 0) {
                    Divider()
                    Observing(store.tabManager) {
                        HStack(spacing: 0) {
                            braveButton(.back, enabled: canBack)
                            braveButton(.forward, enabled: canForward)
                            braveButton(.newTab)
                            braveButton(.tabs)
                            Button { showBraveMenu = true } label: {
                                Image(systemName: "line.3.horizontal")
                                    .font(.system(size: 20 * ui, weight: .regular))
                                    .foregroundStyle(.primary)
                                    .frame(maxWidth: .infinity, minHeight: braveBottomHeight)
                                    .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .accessibilityLabel(L("Menu"))
                        }
                        .frame(height: braveBottomHeight)
                    }
                    Color.clear.frame(height: safe.bottom)
                }
                .background(Color(.systemBackground))
            }
        }
        .ignoresSafeArea()
    }

    private var braveAddress: some View {
        Observing(store.tabManager) {
            HStack(spacing: 8) {
                Button(action: beginEditing) {
                    HStack(spacing: 7) {
                        if store.selectedTab?.isPrivate == true {
                            Image(systemName: "hand.raised.fill").font(.system(size: 12 * ui)).foregroundStyle(.secondary)
                        } else if store.selectedTab?.url?.scheme == "https" {
                            Image(systemName: "lock.fill").font(.system(size: 12 * ui)).foregroundStyle(.secondary)
                        } else if store.selectedTab?.url == nil {
                            Image(systemName: "magnifyingglass").font(.system(size: 15 * ui)).foregroundStyle(.secondary)
                        }
                        Text(store.selectedTab?.url == nil ? L("Rechercher ou saisir une adresse") : domain)
                            .font(.system(size: 16 * ui))
                            .foregroundStyle(store.selectedTab?.url == nil ? .secondary : .primary)
                            .lineLimit(1)
                        Spacer(minLength: 0)
                    }
                    .frame(maxHeight: .infinity)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                if store.selectedTab?.url != nil {
                    Button { store.perform(.reload) } label: {
                        ReloadGlyph(load: store.tabManager.loadState, size: 15 * ui, weight: .medium, tint: .secondary)
                            .frame(width: 30 * ui, height: 40 * ui)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(.leading, 12).padding(.trailing, 6)
            .frame(height: 40 * ui)
            .background(RoundedRectangle(cornerRadius: 10 * ui, style: .continuous).fill(Color(.secondarySystemFill)))
        }
    }

    private func braveButton(_ a: ToolbarAction, enabled: Bool = true) -> some View {
        Button { store.perform(a) } label: {
            ActionGlyph(tabManager: store.tabManager, action: a, size: (a == .tabs ? 18 : 20) * ui)
                .frame(maxWidth: .infinity, minHeight: braveBottomHeight)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(!enabled)
        .opacity(enabled ? 1 : 0.35)
        .accessibilityLabel(a.label)
    }

    private func toast(_ text: String) -> some View {
        Text(text)
            .font(.system(size: 16, weight: .semibold))
            .padding(.horizontal, 18).padding(.vertical, 11)
            .background(.regularMaterial, in: Capsule())
            .shadow(color: .black.opacity(0.12), radius: 12, y: 4)
            .frame(maxHeight: .infinity, alignment: .top)
            .padding(.top, 8)
            .transition(.move(edge: .top).combined(with: .opacity))
    }

    // MARK: Comportements

    /// Défilement : la barre se réduit après ~40 pt vers le bas et revient après ~24 pt vers le haut (distance cumulée
    /// dans un même sens). Les marges de la page ne bougent pas : seule la barre change.
    private func handleScroll(_ delta: CGFloat) {
        guard !brave, !store.isEditingAddress else { scrollRun.value = 0; return }
        if delta <= -1000 { scrollRun.value = 0; if store.barsHidden { store.barsHidden = false }; return }
        let run = scrollRun.value
        scrollRun.value = (run >= 0) == (delta >= 0) ? run + delta : delta
        if scrollRun.value > 40, !store.barsHidden { store.barsHidden = true; scrollRun.value = 0 }
        else if scrollRun.value < -24, store.barsHidden { store.barsHidden = false; scrollRun.value = 0 }
    }

    /// Les réglages modifiés s'appliquent immédiatement aux pages ouvertes.
    private func applyChanges(_ old: Settings, _ new: Settings) {
        let tm = store.tabManager
        if old.textZoom != new.textZoom || old.edgeSwipeNavigation != new.edgeSwipeNavigation { tm.applySettings() }
        if old.blockAds != new.blockAds || old.blockTrackers != new.blockTrackers || old.blockCookieBanners != new.blockCookieBanners
            || old.blockerDisabledHosts != new.blockerDisabledHosts { tm.applyRules() }
        if old.darkenSites != new.darkenSites || old.darkenOnlyInDarkMode != new.darkenOnlyInDarkMode { tm.refreshDarken() }
        if old.desktopByDefault != new.desktopByDefault || old.customUserAgent != new.customUserAgent {
            tm.applyUserAgentToOpenTabs()
        }
        if old.appIcon != new.appIcon { store.syncAppIcon() }
        if old.browserInterface != new.browserInterface { store.barsHidden = false }
    }

    /// Marge des aperçus de barre dans les réglages.
    static let floatMargin: CGFloat = 18
}

extension Color {
    static let braveOrange = Color(red: 0.984, green: 0.329, blue: 0.169)
}

extension View {
    /// Cercle en verre (boutons ronds de Safari iOS 26).
    @ViewBuilder func glassCircle() -> some View {
        if #available(iOS 26.0, *) {
            self.glassEffect(.regular.interactive(), in: Circle())
        } else {
            self.background(.regularMaterial, in: Circle())
                .overlay(Circle().strokeBorder(Color.primary.opacity(0.08), lineWidth: 0.5))
                .shadow(color: .black.opacity(0.12), radius: 14, y: 4)
        }
    }

    /// Capsule en verre : Liquid Glass sur iOS 26, verre dépoli du système avant.
    @ViewBuilder func glassCapsule() -> some View {
        if #available(iOS 26.0, *) {
            self.glassEffect(.regular.interactive(), in: Capsule())
        } else {
            self.background(.regularMaterial, in: Capsule())
                .overlay(Capsule().strokeBorder(Color.primary.opacity(0.08), lineWidth: 0.5))
                .shadow(color: .black.opacity(0.12), radius: 14, y: 4)
        }
    }
}

/// Regroupe les éléments en verre (iOS 26 : ils se fondent entre eux comme dans Safari).
struct GlassGroup<Content: View>: View {
    @ViewBuilder let content: () -> Content
    var body: some View {
        if #available(iOS 26.0, *) { GlassEffectContainer(spacing: 8) { content() } } else { content() }
    }
}

/// Entrées du menu ⋯ (Safari) et du menu Brave.
enum MenuEntry: Hashable {
    case share, addBookmark, newTab, tabs, bookmarks, history, passwords, forward, find, reader, translate, desktopSite
    case newPrivateTab, settings, closeTab
    var action: ToolbarAction? {
        switch self {
        case .share: return .share; case .addBookmark: return .addBookmark; case .newTab: return .newTab; case .tabs: return .tabs
        case .bookmarks: return .bookmarks; case .history: return .history; case .passwords: return nil; case .forward: return .forward
        case .find: return .find; case .reader: return .reader; case .translate: return .translate; case .desktopSite: return .desktopSite
        case .newPrivateTab: return .newPrivateTab; case .settings: return .settings; case .closeTab: return .closeTab
        }
    }
    @MainActor func label(_ store: BrowserStore) -> String {
        switch self {
        case .passwords: return L("Mots de passe")
        case .tabs: return L("Tous les onglets")
        case .addBookmark: return store.selectedTab.map(store.isBookmarked) == true ? L("Retirer des favoris") : L("Ajouter aux favoris")
        default: return action?.label ?? ""
        }
    }
    @MainActor func symbol(_ store: BrowserStore) -> String {
        switch self {
        case .passwords: return "key"
        case .tabs: return "square.on.square"
        case .addBookmark: return store.selectedTab.map(store.isBookmarked) == true ? "star.fill" : "star"
        default: return action?.symbol ?? "circle"
        }
    }
}

/// Barre de progression orange sous l'adresse (Brave).
struct BraveProgress: View {
    @EnvironmentObject var store: BrowserStore
    var body: some View { BraveProgressLine(load: store.tabManager.loadState, id: store.selectedTabID) }
}
private struct BraveProgressLine: View {
    @ObservedObject var load: LoadState
    let id: UUID?
    var body: some View {
        let loading = id.map { load.loading.contains($0) } ?? false
        let p = id.flatMap { load.progress[$0] } ?? 0
        GeometryReader { g in
            Rectangle().fill(Color.braveOrange)
                .frame(width: g.size.width * CGFloat(loading ? max(0.08, p) : 0), height: 2)
                .animation(.easeOut(duration: 0.2), value: p)
        }
        .frame(height: 2)
        .opacity(loading ? 1 : 0)
        .allowsHitTesting(false)
    }
}

/// Menu de l'interface Brave : rangée d'icônes puis liste (feuille du bas).
struct BraveMenuSheet: View {
    @EnvironmentObject var store: BrowserStore
    let run: (ToolbarAction) -> Void
    var passwords: () -> Void = {}
    var body: some View {
        NavigationStack {
            List {
                Section {
                    HStack(spacing: 0) {
                        tile("star", L("Favoris")) { run(.bookmarks) }
                        tile("clock", L("Historique")) { run(.history) }
                        tile("key", L("Mots de passe")) { passwords() }
                        tile("gearshape", L("Réglages")) { run(.settings) }
                    }
                    .listRowInsets(EdgeInsets(top: 8, leading: 4, bottom: 8, trailing: 4))
                }
                Section {
                    row(.newTab); row(.newPrivateTab)
                }
                Section {
                    row(.share); row(.addBookmark); row(.find); row(.translate); row(.reader); row(.desktopSite)
                }
            }
            .listStyle(.insetGrouped)
            .navigationTitle("Qafila")
            .navigationBarTitleDisplayMode(.inline)
        }
        .tint(Color.primary)
    }
    private func tile(_ symbol: String, _ title: String, _ act: @escaping () -> Void) -> some View {
        Button(action: act) {
            VStack(spacing: 6) {
                Image(systemName: symbol).font(.system(size: 21, weight: .regular)).frame(height: 26)
                Text(title).font(.system(size: 12)).lineLimit(1).minimumScaleFactor(0.8)
            }
            .foregroundStyle(.primary)
            .frame(maxWidth: .infinity)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
    private func row(_ a: ToolbarAction) -> some View {
        Button { run(a) } label: {
            Label {
                Text(a == .addBookmark && store.selectedTab.map(store.isBookmarked) == true ? L("Retirer des favoris") : a.label).foregroundStyle(.primary)
            } icon: {
                Image(systemName: a == .addBookmark ? "star" : a.symbol).foregroundStyle(.primary)
            }
        }
    }
}

/// Boucliers (Brave) : bloqueur actif ou coupé pour le site.
struct ShieldsSheet: View {
    @EnvironmentObject var store: BrowserStore
    var body: some View {
        let tab = store.selectedTab
        let host = tab?.url?.host ?? ""
        let on = store.isBlockerActive(for: tab?.url)
        VStack(spacing: 16) {
            Image(systemName: on ? "shield.lefthalf.filled" : "shield.slash")
                .font(.system(size: 44, weight: .regular))
                .foregroundStyle(on ? Color.braveOrange : Color.secondary)
            Text(host.isEmpty ? L("Boucliers") : host).font(.system(size: 17, weight: .semibold)).lineLimit(1)
            Toggle(isOn: Binding(get: { on }, set: { _ in if tab != nil { store.perform(.blocker) } })) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(on ? L("Boucliers ACTIVÉS") : L("Boucliers DÉSACTIVÉS")).font(.system(size: 16, weight: .semibold))
                    Text(L("Publicités, traqueurs et bandeaux de cookies bloqués sur ce site.")).font(.system(size: 13)).foregroundStyle(.secondary)
                }
            }
            .tint(Color.braveOrange)
            .disabled(host.isEmpty)
            .padding(14)
            .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Color(.secondarySystemBackground)))
        }
        .padding(20)
    }
}

/// Redessine son contenu quand le gestionnaire d'onglets change (navigation possible, couleur de la page…),
/// sans redessiner tout l'écran.
struct Observing<Content: View>: View {
    @ObservedObject var tm: TabManager
    let content: () -> Content
    init(_ tm: TabManager, @ViewBuilder content: @escaping () -> Content) { self.tm = tm; self.content = content }
    var body: some View { content() }
}

/// Boîtes mutables sans observation (mesures qui ne doivent pas provoquer de redessin).
final class FrameBox { var frame: CGRect = .zero }
final class ValueBox { var value: CGFloat = 0 }

/// Apparition d'une carte (gardé pour l'aperçu des réglages).
struct MenuPop: ViewModifier {
    var progress: CGFloat
    var anchor: UnitPoint
    func body(content: Content) -> some View {
        content
            .scaleEffect(0.18 + 0.82 * progress, anchor: anchor)
            .blur(radius: (1 - progress) * 6)
            .opacity(Double(min(1, progress * 1.6)))
    }
}
