package main

import (
	"strings"
	"testing"
)

// The two GraphQL answers of a video pin's page, as Pinterest sent them
// without cookies (measured, December 2026; URLs shortened to their
// signature, other fields left out).
const relayVideoPage = `<script data-relay-completed-request="true">window.__PWS_RELAY_REGISTER_COMPLETED_REQUEST__("q1", {"data":{"v3GetPinQueryv2":{"data":{"__typename":"Pin","entityId":"10485011616623401","isVideo":false,"storyPinData":null,"videoStatus":null,"images_orig":{"url":"https://i.pinimg.com/originals/aa/bb/cc/x.jpg","width":1080,"height":1080},"videos":{"id":"VmlkZW86NDg4","entityId":"4883988292265064659","signature":"e3ff79950d66cff75d101ff3ff37a1c6","videoUrls":["https://v1.pinimg.com/videos/iht/hls/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.m3u8"],"videoList":{"__typename":"VideoList","vHLSV4":{"captionsUrls":null,"duration":113780,"height":1080,"width":1080,"url":"https://v1.pinimg.com/videos/iht/hls/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.m3u8"},"v720P":{"captionsUrls":null,"duration":113780,"height":1080,"width":1080,"url":"https://v1.pinimg.com/videos/mc/720p/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.mp4"}}}}}}})</script>
<script data-relay-completed-request="true">window.__PWS_RELAY_REGISTER_COMPLETED_REQUEST__("q2", {"data":{"v3GetPinQueryv2":{"data":{"__typename":"Pin","entityId":"10485011616623401","isVideo":false,"storyPinData":null,"videos":{"id":"VmlkZW86NDg4","entityId":"4883988292265064659","duration":113780,"seoViewCount":"647872","videoList":{"__typename":"VideoList","vHLSV3MOBILE":{"__typename":"VideoDetail","thumbnail":"https://i.pinimg.com/videos/thumbnails/originals/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.0000000.jpg","width":1080,"height":1080,"url":"https://v1.pinimg.com/videos/iht/hls/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6_mobile.m3u8"},"vHLSV4":{"__typename":"VideoDetail","thumbnail":"https://i.pinimg.com/videos/thumbnails/originals/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.0000000.jpg","width":1080,"height":1080,"url":"https://v1.pinimg.com/videos/iht/hls/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.m3u8","duration":113780},"v720P":{"__typename":"VideoDetail","thumbnail":"https://i.pinimg.com/videos/thumbnails/originals/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.0000000.jpg","width":1080,"height":1080,"url":"https://v1.pinimg.com/videos/mc/720p/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.mp4","duration":113780}}}}}}})</script>`

// The same video in PinResource, as Pinterest sent it with cookies.
const restVideo = `{"node_id":"VmlkZW86NDg4","id":"4883988292265064659","video_list":{"V_720P":{"url":"https://v1.pinimg.com/videos/mc/720p/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.mp4","width":1080,"height":1080,"duration":113780},"V_HLSV4":{"url":"https://v1.pinimg.com/videos/iht/hls/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6.m3u8","width":1080,"height":1080,"duration":113780},"V_HLSV3_MOBILE":{"url":"https://v1.pinimg.com/videos/iht/hls/e3/ff/79/e3ff79950d66cff75d101ff3ff37a1c6_mobile.m3u8","width":1080,"height":1080}}}`

func TestVideoBothForms(t *testing.T) {
	p := relayPin([]byte(relayVideoPage), "10485011616623401")
	if p == nil {
		t.Fatal("relayPin: nil")
	}
	g, r := pinVideoPath(p.Videos, p.StoryPin), pinVideoPath([]byte(restVideo))
	if g == "" || g != r {
		t.Fatalf("GraphQL gives %q, PinResource %q", g, r)
	}
	if !strings.Contains(string(p.Videos), `"V_720P"`) || !strings.Contains(string(p.Videos), `"V_HLSV3_MOBILE"`) {
		t.Errorf("GraphQL video formats not named as PinResource's: %.200s", p.Videos)
	}
}

func TestVideoFormat(t *testing.T) {
	for in, want := range map[string]string{"v720P": "V_720P", "vHLSV4": "V_HLSV4", "vHLSV3MOBILE": "V_HLSV3_MOBILE", "vEXP4": "V_EXP4"} {
		if got := videoFormat(in); got != want {
			t.Errorf("videoFormat(%q) = %q, want %q", in, got, want)
		}
	}
}

// A page of a pin or profile that doesn't exist, as Pinterest sends it with
// cookies (measured): its resource carries Pinterest's 404, and no data.
func TestMissingInResources(t *testing.T) {
	page := []byte(`<script id="__PWS_INITIAL_PROPS__" type="application/json">{"initialReduxState":{"resources":{"UserResource":{"k":{"fetching":false,"error":{"message":"404 - ...","httpStatus":404},"data":null}}}}}</script>`)
	u := pageResources(page)["UserResource"]
	if len(u) != 1 || u[0].Error == nil || u[0].Error.HTTPStatus != 404 || string(u[0].Data) != "null" {
		t.Fatalf("got %+v", u)
	}
}
