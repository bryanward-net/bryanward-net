---
title: "Design Philosophy for eduroam Wi-Fi Networking"
slug: "design-philosophy-for-eduroam-wi-fi-networking"
date: "2026-12-22T22:07:41"
categories: ["Uncategorized"]
tags: []
draft: true
sitemap: false
---
LCMI – Least Capable, Most Important. It’s a term often used by Wi-Fi engineers to refer to the oldest, most painful to work with client devices that must be supported on a network. In many environments, these typically end up being some ancient 802.11b-only devices that are critical to business or facility operations and they absolutely cannot be upgraded or replaced because of reasons that make little logical sense to the network engineer tasked with supporting them.

<!--more-->

In the Higher-Ed vertical, we do have to support devices like this; they are typically handled by special-purpose SSIDs that are broadcast only in the areas where these devices exist. The main campus-wide SSID, however, can then usually be configured using modern best practices and all the Wi-Fi bells and whistles.

Enter eduroam.

(This article is not going to be an explanation of what eduroam is. For information on that, please refer to a search engine of your choosing.)

My philosophy for eduroam, whether it be your campus’s primary SSID<sup id="fnref:1"><a href="#fn:1" class="footnote" rel="footnote" role="doc-noteref" title="At the campus where I work, eduroam is the primary SSID.">1</a></sup> or not, lies somewhere between LCMI and Latest-and-Greatest. eduroam is all about providing free, frictionless, and secure internet access to users from member institutions. It’s important to keep that in mind.

There have been countless webinars, whitepapers, and presentations about Wi-Fi design for higher education. Many of them speak about challenges involving the age or construction of buildings, the number of consumer-grade devices students have, never-before-heard-of devices that faculty and researchers use, and navigating resource constraints. All of that is, for certain, true. Few of these presentations have spoken about the considerations for operating an eduroam SSID when looked at from the perspective of a user.

Where I work, we have the luxury that the devices used by our students are typically no older than 5 years. Here, it’s a valid assumption that every incoming student arrives with a brand-new laptop. It’s often a gift from a parent or relative as they send their kids off to school<sup id="fnref:2"><a href="#fn:2" class="footnote" rel="footnote" role="doc-noteref" title="Scholarship or grant money is often available for students to purchase a laptop where this is not the case.">2</a></sup>. Since it takes approximately 4 years to complete a bachelor’s degree, it’s very likely that a graduating senior student’s oldest device will be the one they arrived with as a freshman.

That same observation is likely true for most other colleges – many have formal, written, minimum requirements for computers to be used by students<sup id="fnref:3"><a href="#fn:3" class="footnote" rel="footnote" role="doc-noteref" title="https://computerstore.dartmouth.edu/products/computer-requirements-incoming-students">3</a></sup>. These requirements are often driven by required software packages needed for coursework, support capabilities of the IT helpdesk, and/or cybersecurity policy<sup id="fnref:4"><a href="#fn:4" class="footnote" rel="footnote" role="doc-noteref" title="Using cyber security is a great way to drive minimum requirements. For instance, PCI-DSS 4.0.1 section 6.3.3 requires that critical vulnerabilities on devices be patched within one month of a patch’s availability. If a device is too old to be receiving patches from the vendor, it’s out of compliance and cannot be used for payment processing.">4</a></sup>. While these policies often do not include specific technical features, they almost always specify an operating system version. The requirements of that OS version can then be used to infer which hardware capabilities are available on the device. For instance, Apple’s macOS Monterey (12)<sup id="fnref:5"><a href="#fn:5" class="footnote" rel="footnote" role="doc-noteref" title="Which is already end-of-support as of the time of writing this article.">5</a></sup> is compatible with the computers listed here: <https://support.apple.com/en-us/103260> , the oldest/least capable laptop being the MacBook Air from Early 2015 (<https://support.apple.com/en-us/112441>). That device supports 802.11a/b/g/n/ac, which further implies 2.4GHz and 5GHz Wi-Fi support. Other technical capabilities of the device can be determined by looking at regulatory filings and test reports, such as those required by the FCC, or by using diagnostic tools like Josh Schmelzle’s Profiler<sup id="fnref:6"><a href="#fn:6" class="footnote" rel="footnote" role="doc-noteref" title="No mention of the Profiler app can be made without also acknowledging Mike Albano’s database of profiled devices at clients.mikealbano.com, or François Vergès’ modern implementation at clients.semfio-apps.com. Both are tremendously valuable resources.">6</a></sup> app on the WLANPi (<https://userguide.wlanpi.com/wlan-pi-os/wlan-pi-profiler>).

All that said, not every eduroam user has such a modern device. There are many colleges that are eduroam members that serve students who do not have the luxury of working with a newer or more capable laptop. Retail stores even still sell devices that are 2.4GHz 802.11b/g/n only! They are more value-oriented and economical, but still get the job done for students who may be struggling financially or whose course of study does not rely on computing<sup id="fnref:7"><a href="#fn:7" class="footnote" rel="footnote" role="doc-noteref" title="Yes, that reality does exist.">7</a></sup>. Some modern operating systems such as Windows 11<sup id="fnref:8"><a href="#fn:8" class="footnote" rel="footnote" role="doc-noteref" title="See https://www.microsoft.com/en-us/windows/windows-11-specifications. Windows 11 only requires Internet access for initial setup with a Microsoft Account and “to perform updates and to download and take advantage of some features.”">8</a></sup> and Chrome OS<sup id="fnref:9"><a href="#fn:9" class="footnote" rel="footnote" role="doc-noteref" title="See https://support.google.com/chromeosflex/answer/11513815. Using Chrome OS Flex on supported hardware guarantees network functionality for “Wi-Fi, Ethernet, or both, if present” (emphasis mine).">9</a></sup> don’t even have any minimum networking requirements! (My Windows 11 PC even has driver support for the long-unsupported Intel Wi-Fi Link 5100 BG, which was released in 2008!)

When managing an eduroam network, it’s important to keep in mind that users of the eduroam service might be visiting from institutions that don’t have the same minimum requirements as where you are. The eduroam SSID should be configured to accommodate those users’ devices as well, not just the ones commonly used by your own students, staff, and faculty.

What does that mean in practice? Well, let’s start with the low-hanging fruit. Supporting WPA2-Enterprise is a given. That’s the core technology that eduroam relies upon for authentication. It leverages 802.1X and RADIUS for communication between the eduroam service provider’s network infrastructure and the identity provider’s servers for approving user access. Although WPA3-Enterprise is now considered the best practice, not all devices that may connect to eduroam support it. While I’m not a fan of WPA2/3 Transition Mode due to security concerns such as downgrade attacks, I still view WPA2 support as a requirement for operating an eduroam network today. Fortunately, there’s not too much difference between WPA2-Enterprise and WPA3-Enterprise – requirement of 802.1w’s Protected Management Frames is only the change of note.

Now, let’s talk about bands. As I mentioned, some devices only support 2.4GHz. Although it’s not forbidden by eduroam policies to disable 2.4GHz on a campus, I do not view that as a wise choice. I’ve participated in many discussions about poor Wi-Fi network performance being tracked down to clients connected to the 2.4GHz band. While, yes, the 2.4GHz band is not ideal for a reliable and performant connection, I do not believe it should be entirely disabled. If a Wi-Fi network is properly designed and installed, there should be adequate 5GHz (and 6GHz) coverage everywhere the network is offered. Disabling 2.4GHz is a cheap and easy way to force clients to use 5GHz, but think about why a client might be using 2.4GHz to begin with. Most clients will prefer to use the 5GHz (or 6GHz) band if it’s available. They’ll only switch to the 2.4GHz band for one of a few reasons:

One, the 5GHz signal strength is inadequate. A client will have a faster connection on 2.4GHz with a data rate of 54mbps than it will on 5GHz with a data rate of 6mbps.<sup id="fnref:10"><a href="#fn:10" class="footnote" rel="footnote" role="doc-noteref" title="This has also been a big issue with cellular networks. Due to the placement of towers and propagation of signal, I’ve observed many times that a smartphone will often have a more performant connection when connected to a 4G network at a higher RSSI than a 5G network with a lower RSSI, all other things equal.">10</a></sup> Having poor RSSI on a 5GHz channel will often result in slower speeds than a better RSSI on a 2.4GHz channel. This usually stems from improper AP placement within a building.

A second reason while a client may prefer 2.4GHz over 5GHz is when the client device is roaming. Ideally, a client will be able to seamlessly roam between 5GHz channels as it physically moves throughout a building. But, even the best Wi-Fi designs are subject to the bounds of physics and finances. It’s very likely that a client will choose to roam onto a 2.4GHz channel as it reaches the end of a hallway, turns a corner, or leaves one building and enters another. It’s better to accept (and plan for) this behavior than to remove the 2.4GHz channels from your band plan. From a client perspective, maintaining a less-than-ideal connection while roaming is better than fully disconnecting and having to reconnect. A 2.4GHz network can sustain a typical VoIP call, for example. It’s better for your users to be able to keep that call connected while walking between buildings than it is for that call to be dropped as they’re turning the corner of a long hallway.

A third reason why a device might prefer a 2.4GHz channel is that it is in power saving mode. Some modern devices will intentionally shift to using a 2.4GHz 1x1:1 SISO connection in order to save power. When the battery level in a smartphone drops into that dreaded red zone, they will begin to throttle CPU speed, display refresh rate, and even cellular and Wi-Fi radio capabilities. What good is a 4x4:4 Wi-Fi 7 connection if there’s no battery power left to use it? It’s best to switch to an 802.11n 2.4GHz connection and let the battery last for another hour. Sometimes, devices will perform similar throttling even though the battery level is still fairly high. When your smartphone is in your pocket (such as when you should be paying attention to the professor in class), why is a full-speed Wi-Fi connection needed? Connecting to a 2.4GHz network in that scenario allows the device to use less power, but still receive push notifications, text messages, and signaling for incoming phone calls. When the device wakes up, it will upshift to a 5GHz or 6GHz connection<sup id="fnref:11"><a href="#fn:11" class="footnote" rel="footnote" role="doc-noteref" title="Wired devices do this too! I frequently see desktop computers downshift their ethernet ports to a 10mbps connection while they are in sleep or standby mode. They will reconnect at 1000mbps when they awaken the next morning, or when they receive data overnight asking them to download system updates. This is entirely unrelated to Wake-on-LAN and Energy Efficient Ethernet (EEE) technologies, although both of those do play an important role in power-saving for wired devices, too.">11</a></sup> to provide a better experience for the user. I suggest you try it – next time your phone’s battery has reached critically low levels, see what a speed test’s results look like.

Let’s shift our perspective slightly. So far, this article has been with the lens of managing an eduroam network where visitors are coming to your campus. How about the other way around? What about when your users are the visitors on someone else’s campus? Ensuring that the eduroam profiles that get installed on your users’ devices are configured in a compatible fashion is also essential. The profiles, therefore, cannot require certain features, such as WPA3 or 5GHz band operation only. There’s a very high chance that a location your users will visit only offers 2.4GHz service in some areas<sup id="fnref:12"><a href="#fn:12" class="footnote" rel="footnote" role="doc-noteref" title="Or more likely, their 5GHz service has poor coverage.">12</a></sup>, or only runs APs that offer WPA2 support, or otherwise has 802.1w disabled on their infrastructure. It’s unwise to configure a client profile that mandates WPA3 connectivity with protected management frames, or to aggressively enforce use of the 5GHz and 6GHz bands only. Doing so will result in your users’ devices being unable to connect to eduroam in such locations.

But how then can we ensure our users’ devices are using the newest bells and whistles, should they be available in a location? I’ve observed, on modern client devices, that even though a device’s eduroam profile is only configured for WPA2, the device will use WPA3 and 802.11w if they are supported by the access point.<sup id="fnref:13"><a href="#fn:13" class="footnote" rel="footnote" role="doc-noteref" title="This is visible in looking at the connection details from the AP’s perspective. Many client OSes will still report that WPA2 is in use, even though they have negotiated a WPA3 connection.">13</a></sup> Similarly, a device will use 802.11k/v/r and connect to 6GHz channels, if both the client and AP support them, regardless of the profile configuration.

One technical configuration that eduroam policy does require, is the acceptance of all EAP types and methods on your infrastructure’s APs and RADIUS server. Although your clients and IdP service may be configured to use EAP-TLS, I would bet that most eduroam visitors on your network are still using EAP-PEAP/MSCHAPv2. Based on data from Internet2<sup id="fnref:14"><a href="#fn:14" class="footnote" rel="footnote" role="doc-noteref" title="Thank you, Mary!">14</a></sup>, the US eduroam NRO, showed that 76% of authentications in 2025 were using PEAP, 17% were using EAP-TLS, and 6% were using TTLS. Amazingly (and frighteningly) some visitors were using EAP-MSCHAPv2 *without* PEAP<sup id="fnref:15"><a href="#fn:15" class="footnote" rel="footnote" role="doc-noteref" title="PEAP provides a protective wrapper around the insecure MSCHAPv2 method. This is scary.">15</a></sup> and LEAP<sup id="fnref:16"><a href="#fn:16" class="footnote" rel="footnote" role="doc-noteref" title="LEAP is a pre-standard method of managing WEP keys. Yes, WEP. Since eduroam is based on WPA2, I wonder how this even works!">16</a></sup>,<sup id="fnref:17"><a href="#fn:17" class="footnote" rel="footnote" role="doc-noteref" title="https://en.wikipedia.org/wiki/Lightweight_Extensible_Authentication_Protocol">17</a></sup>. (If you’re reading this and you’re using either of these methods for your eduroam clients, you seriously need to fix things.)

![image]({{ "/assets/img/posts/2026-12-22-image1.png" | relative_url }})
{: style="text-align: center"}

![image]({{ "/assets/img/posts/2026-12-22-image2.png" | relative_url }})
{: style="text-align: center"}

2025 eduroam US Authentication Method Statistics
{: style="text-align: center"}

In the future, I both hope and expect my stance on some of these topics to continue to evolve. I would love to see that no more eduroam users are connecting with WPA2, that they all support 802.11r and .11w, and that nobody is using MSCHAPv2 (even with PEAP) for authentication anymore. I’d also love to see that every device is able to support 6GHz in a power-efficient manner, and that there’s 6GHz coverage everywhere it’s needed. But I also don’t think that’s going to be a reality for quite a long time. I expect to be able to flip the switch and enforce WPA3 without causing trouble before I can turn off 2.4GHz campus-wide. These kinds of changes, however, should be coordinated with the eduroam SP community. Perhaps in the not-too-distant future, network analytics will show that WPA3 is fully supported by all eduroam clients and that the eduroam SPs, collectively, can agree on a timeline to remove support for WPA2 and WPA2/3 Transition Mode. This is one network flag day event I would actually look forward to working towards.

If you’re an eduroam service provider, and you agree, disagree, or otherwise have opinions on these topics, please reach out. I’m always looking to hear perspectives from others, learn something new, and broaden my own understanding of what the current eduroam landscape is and what the best practices should be.

---

<div class="footnotes" role="doc-endnotes" markdown="1">
<ol markdown="1">
<li id="fn:1" markdown="1">
At the campus where I work, eduroam is the primary SSID. <a href="#fnref:1" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:2" markdown="1">
Scholarship or grant money is often available for students to purchase a laptop where this is not the case. <a href="#fnref:2" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:3" markdown="1">
<https://computerstore.dartmouth.edu/products/computer-requirements-incoming-students> <a href="#fnref:3" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:4" markdown="1">
Using cyber security is a great way to drive minimum requirements. For instance, PCI-DSS 4.0.1 section 6.3.3 requires that critical vulnerabilities on devices be patched within one month of a patch’s availability. If a device is too old to be receiving patches from the vendor, it’s out of compliance and cannot be used for payment processing. <a href="#fnref:4" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:5" markdown="1">
Which is already end-of-support as of the time of writing this article. <a href="#fnref:5" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:6" markdown="1">
No mention of the Profiler app can be made without also acknowledging Mike Albano’s database of profiled devices at [clients.mikealbano.com](http://clients.mikealbano.com/), or François Vergès’ modern implementation at [clients.semfio-apps.com](http://clients.semfio-apps.com/). Both are tremendously valuable resources. <a href="#fnref:6" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:7" markdown="1">
Yes, that reality does exist. <a href="#fnref:7" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:8" markdown="1">
See <https://www.microsoft.com/en-us/windows/windows-11-specifications>. Windows 11 only requires Internet access for initial setup with a Microsoft Account and “to perform updates and to download and take advantage of some features.” <a href="#fnref:8" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:9" markdown="1">
See <https://support.google.com/chromeosflex/answer/11513815>. Using Chrome OS Flex on supported hardware guarantees network functionality for “Wi-Fi, Ethernet, or both, **if present**” (emphasis mine). <a href="#fnref:9" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:10" markdown="1">
This has also been a big issue with cellular networks. Due to the placement of towers and propagation of signal, I’ve observed many times that a smartphone will often have a more performant connection when connected to a 4G network at a higher RSSI than a 5G network with a lower RSSI, all other things equal. <a href="#fnref:10" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:11" markdown="1">
Wired devices do this too! I frequently see desktop computers downshift their ethernet ports to a 10mbps connection while they are in sleep or standby mode. They will reconnect at 1000mbps when they awaken the next morning, or when they receive data overnight asking them to download system updates. This is entirely unrelated to Wake-on-LAN and Energy Efficient Ethernet (EEE) technologies, although both of those do play an important role in power-saving for wired devices, too. <a href="#fnref:11" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:12" markdown="1">
Or more likely, their 5GHz service has poor coverage. <a href="#fnref:12" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:13" markdown="1">
This is visible in looking at the connection details from the AP’s perspective. Many client OSes will still report that WPA2 is in use, even though they have negotiated a WPA3 connection. <a href="#fnref:13" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:14" markdown="1">
Thank you, Mary! <a href="#fnref:14" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:15" markdown="1">
PEAP provides a protective wrapper around the insecure MSCHAPv2 method. This is scary. <a href="#fnref:15" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:16" markdown="1">
LEAP is a pre-standard method of managing WEP keys. Yes, WEP. Since eduroam is based on WPA2, I wonder how this even works! <a href="#fnref:16" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
<li id="fn:17" markdown="1">
<https://en.wikipedia.org/wiki/Lightweight_Extensible_Authentication_Protocol> <a href="#fnref:17" class="reversefootnote" role="doc-backlink">&#8617;</a>
</li>
</ol>
</div>
