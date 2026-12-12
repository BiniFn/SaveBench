import SwiftUI
import WebKit

/// Show the public site's own live graph, not reconstructed or fabricated data.
/// No app credentials are supplied. Fall back to the complete page if the
/// public dashboard's markup changes.
struct GarlicSavesStatsBrowser:View {
    @Environment(\.dismiss) private var dismiss
    @State private var graphOnly=true
    @State private var reload=0
    @State private var loading=true
    @State private var failed=false
    @State private var focused=false
    private let url=URL(string:"https://garlicsaves.com/stats")!

    var body:some View {
        NavigationStack {
            VStack(spacing:0) {
                if failed {
                    ContentUnavailableView {
                        Label("Unable to load statistics",systemImage:"wifi.exclamationmark")
                    } description:{
                        Text("Check your connection and try again.")
                    } actions:{
                        Button("Retry"){reload+=1}.buttonStyle(.borderedProminent)
                        Link("Open full statistics",destination:url)
                    }
                } else {
                    if loading {ProgressView().padding(8)}
                    if !loading && graphOnly && !focused {
                        Text("Showing the full statistics page if the chart cannot be isolated.").garlicFont(.caption).foregroundStyle(.secondary).padding(8)
                    }
                    StatsGraphWebView(graphOnly:graphOnly,reload:reload,loading:$loading,failed:$failed,focused:$focused)
                }
            }
            .navigationTitle("GarlicSaves Stats")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement:.cancellationAction){Button("Done"){dismiss()}}
                ToolbarItem(placement:.primaryAction){
                    Menu {
                        Button {graphOnly.toggle()} label:{
                            Label(LocalizedStringKey(graphOnly ? "Show full statistics" : "Show graph only"),systemImage:graphOnly ? "list.bullet" : "chart.bar.xaxis")
                        }
                        Button {reload+=1} label:{Label("Refresh",systemImage:"arrow.clockwise")}
                        Link(destination:url){Label("Open in browser",systemImage:"safari")}
                    } label:{Image(systemName:"ellipsis.circle").accessibilityLabel("Statistics options")}
                }
            }
        }.onChange(of:reload){_,_ in
            if failed {failed=false;loading=true;focused=false}
        }
    }
}

private struct StatsGraphWebView:UIViewRepresentable {
    let graphOnly:Bool
    let reload:Int
    @Binding var loading:Bool
    @Binding var failed:Bool
    @Binding var focused:Bool
    private static let url=URL(string:"https://garlicsaves.com/stats")!

    // Use a bounded structural search for the actual heading and selector.
    // Leave the original chart JS and controls intact. Do not hide anything
    // unless a dedicated chart container can be identified.
    private static let focusScript = """
    (() => {
      document.querySelectorAll('[data-gt-stat-hide]').forEach(el=>el.removeAttribute('data-gt-stat-hide'));
      document.getElementById('gt-stat-focus')?.remove();
      const title=[...document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role="heading"]')]
        .find(el=>el.textContent.trim().toLowerCase()==='saves per minute');
      if (!title) return false;
      let panel=title.parentElement;
      while(panel && panel!==document.body && panel!==document.documentElement) {
        if(panel.querySelector('select') && !/stats by operation/i.test(panel.textContent) &&
           panel.querySelector('canvas,svg,[id*="chart" i],[id*="graph" i],[class*="chart" i],[class*="graph" i]')) break;
        panel=panel.parentElement;
      }
      if (!panel || panel===document.body || panel===document.documentElement) {
        title.scrollIntoView({block:'start'}); return false;
      }
      const style=document.createElement('style');
      style.id='gt-stat-focus';
      style.textContent='[data-gt-stat-hide]{display:none!important;}';
      document.head.appendChild(style);
      for(let node=panel;node && node!==document.body;node=node.parentElement) {
        for(const sibling of node.parentElement.children) {
          if(sibling!==node && !['SCRIPT','STYLE','LINK'].includes(sibling.tagName))
            sibling.setAttribute('data-gt-stat-hide','');
        }
      }
      panel.scrollIntoView({block:'start'});
      window.dispatchEvent(new Event('resize'));
      return true;
    })()
    """
    private static let resetScript = """
    document.querySelectorAll('[data-gt-stat-hide]').forEach(el=>el.removeAttribute('data-gt-stat-hide'));
    document.getElementById('gt-stat-focus')?.remove();
    window.dispatchEvent(new Event('resize'));
    window.scrollTo(0,0);
    """
    func makeCoordinator()->Coordinator {Coordinator(self)}
    func makeUIView(context:Context)->WKWebView {
        let config=WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        let view=WKWebView(frame:.zero,configuration:config)
        view.navigationDelegate=context.coordinator
        context.coordinator.lastReload=reload
        context.coordinator.lastGraphOnly=graphOnly
        view.load(URLRequest(url:Self.url,timeoutInterval:25))
        return view
    }
    func updateUIView(_ view:WKWebView,context:Context){
        let coordinator=context.coordinator
        coordinator.parent=self
        if coordinator.lastReload != reload {
            coordinator.lastReload=reload
            view.load(URLRequest(url:Self.url,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:25))
        } else if coordinator.lastGraphOnly != graphOnly {
            coordinator.lastGraphOnly=graphOnly
            coordinator.applyFocus(view)
        }
    }

    final class Coordinator:NSObject,WKNavigationDelegate {
        var parent:StatsGraphWebView
        var lastReload=0
        var lastGraphOnly=true
        init(_ parent:StatsGraphWebView){self.parent=parent}
        func applyFocus(_ view:WKWebView){
            guard parent.graphOnly else {
                view.evaluateJavaScript(StatsGraphWebView.resetScript,completionHandler:nil)
                parent.focused=false
                return
            }
            view.evaluateJavaScript(StatsGraphWebView.focusScript){[weak self] value,_ in
                guard let self,self.parent.graphOnly else{return}
                self.parent.focused=(value as? Bool)==true
            }
        }
        func webView(_ webView:WKWebView,decidePolicyFor navigationAction:WKNavigationAction,decisionHandler:@escaping (WKNavigationActionPolicy)->Void){
            guard let url=navigationAction.request.url,
                  url.scheme=="https",["garlicsaves.com","www.garlicsaves.com"].contains(url.host?.lowercased() ?? ""),
                  url.path=="/stats" || url.path=="/stats/" else {decisionHandler(.cancel);return}
            decisionHandler(.allow)
        }
        func webView(_ webView:WKWebView,didStartProvisionalNavigation navigation:WKNavigation!){
            parent.loading=true;parent.failed=false;parent.focused=false
        }
        func webView(_ webView:WKWebView,didFinish navigation:WKNavigation!){
            parent.loading=false;applyFocus(webView)
        }
        func webView(_ webView:WKWebView,didFailProvisionalNavigation navigation:WKNavigation!,withError error:Error){
            if (error as NSError).code != NSURLErrorCancelled {parent.loading=false;parent.failed=true}
        }
        func webView(_ webView:WKWebView,didFail navigation:WKNavigation!,withError error:Error){
            if (error as NSError).code != NSURLErrorCancelled {parent.loading=false;parent.failed=true}
        }
    }
}
