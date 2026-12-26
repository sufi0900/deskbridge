import './style.css';
export const metadata={title:'PC Assistant',description:'Your personal computer companion',manifest:'/manifest.json'};
export const viewport={width:'device-width',initialScale:1,themeColor:'#101116',viewportFit:'cover'};
export default function Layout({children}:{children:React.ReactNode}){return <html lang="en"><body>{children}</body></html>}
