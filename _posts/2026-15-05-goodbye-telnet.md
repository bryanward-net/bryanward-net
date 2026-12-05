---
title: "Good bye telnet"
slug: "goodbye-telnet"
date: "2026-12-2T16:50:00"
categories: ["Uncategorized"]
tags: []
---
Microsoft has [deprecated](https://learn.microsoft.com/en-us/windows/whats-new/deprecated-features#deprecated-features) the `telnet` client application and it will be eventually removed from the Windows operating system.

<!--more-->

![image]({{ "/assets/img/posts/2026-12-05-image1.png" | relative_url }})

I know a lot of sysadmins who use `telnet` to test connectivity to remote TCP ports.  It's a fine solution, as the telnet protocol is fairly minimal.  Opening a telnet session to a TCP port proves that bidirectional communication is possible (by virtue of the TCP handshake).  This is an extraordinarily useful test which can help to blame (or rule out) the network when troubleshooting an issue.


The telnet client is probably not installed on your Windows system by default.
Installing it is (was) as simple as checking a box.  (And then waiting an unnecessary amount of time as Windows finishes "Searching for required files".)

![image]({{ "/assets/img/posts/2026-12-05-image2.png" | relative_url }})

Using telnet from a Command Prompt produces a basic TCP Handshake, and then drops you into the session in the terminal.
Pressing `Ctrl-]` and typing `quit <Enter>` closes the TCP session.

But, if you don't properly escape to the Telnet shell, whatever you type in the terminal gets sent to the remote host - even before you press <Enter>:

![image]({{ "/assets/img/posts/2026-12-05-image3.png" | relative_url }})


This is less than ideal.  Depending on the remote system, it may not handle spurious/unexpected data all too well.  If it's an OT device you're testing against, that could even mean a risk of physical damage to equipment or a life safety issue!
It's this reason that I've never been a fan of using telnet for diagnostic purposes.
(Depending on how you've configured your telnet client, it may send additional data even before you get dropped into the session.  The [telnet protocol](https://www.rfc-editor.org/info/std8/) can handle many things such as automatic login and terminal/screen size/feature negotiation.  This protocol-level data may similarly be unexpected by the remote system.)


But, if you know how to speak the protocol the remote system is expecting, you can even interact with it directly!
Watch!

![image]({{ "/assets/img/posts/2026-12-05-image4.png" | relative_url }})

Apparently my HTTP is a bit rusty.


So, what can we use to test bidirectional TCP reachability without telnet?  On Windows PowerShell, there's the [Test-NetConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/test-netconnection) command.
This little tool can test ICMP PING, TCP session establishment, as well as override the local routing tables.


`Test-NetConnection -ComputerName google.com -Port 80`
Results in the most basic TCP Handshake and Session Close.  No payload data is sent or received at all.  Just a basic connection test.

![image]({{ "/assets/img/posts/2026-12-05-image5.png" | relative_url }})

![image]({{ "/assets/img/posts/2026-12-05-image6.png" | relative_url }})

If you're a frequent user of `telnet` for diagnostic purposes, I suggest you start getting in the habit of using `Test-NetConnection` instead.