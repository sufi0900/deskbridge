// Replace the changed suffix at the PC cursor; the phone buffer is a typing
// session, not a readback of the PC document. Never resend an acknowledged prefix.
export function replacement(before:string,after:string){
 const a=Array.from(before),b=Array.from(after);let n=0;
 while(n<a.length&&n<b.length&&a[n]===b[n])n++;
 return {backspaces:a.length-n,text:b.slice(n).join('')};
}
