"""Music identifiers have a separate namespace from the Hollywood catalog."""

from dataclasses import dataclass

GROUPS = {
    "vocal_rights_and_label_governance": """Master and publishing split sheet
Royalty allocation in minor units
Sample clearance evidence register
Signed performance license inventory
Territory and release window report
Label chain-of-title packet
Consent revocation history
Side artist exclusivity review
Session musician credit reconciliation
Derivative work permission matrix
Remix approval routing
Mechanical rights checklist
Neighboring rights register
Label option deadline alerts
Sync exclusivity conflicts
Disputed royalty hold queue
Producer point recoupment schedule
Master ownership transfers
Catalog acquisition due diligence
Label audit evidence export""",
    "songwriting_and_topline_composition": """Songwriter share statement
Publisher affiliation directory
Work identifier sheet
Co-writing session invitations
Lyric revision tracking
Verse structure editor
Topline take comparison
Rhyme and meter notes
Song section markers
Collaborator change approval
Writing camp project folders
Demo version comparison
Hook annotation
Lead sheet proofing
Instrument range review
Lyric translation review
Song title duplicate search
Songwriter catalog search
Composition ownership disputes
Work registration history""",
    "beatmaking_and_multi_genre_production": """Reviewed stem archive
Stem alignment inspection
Instrument source inventory
Tempo map editor
Session grid alignment
Multitrack comp lanes
Drum kit organization
Groove variation editor
Pattern arrangement view
Beat license term comparison
Sample chop markers
Loop boundary analysis
Key compatibility review
Beat marketplace listings
Sound design presets
Instrument bus templates
Producer collaboration notes
Arrangement comparison
Genre reference tags
Beat version history""",
    "approved_vocal_synthesis_and_choirs": """Approved vocal take inventory
Singer language permissions
Rap take comparison
Ad-lib playlist
Synthetic voice design
Choir part assignment
Session singer rate cards
Vocal comping
Breath edit markers
Punch-in suggestions
Pronunciation dictionary
Pitch correction
Formant adjustment
Licensed vocal rendering
Choir arrangement editor
Dubbing performance review
Vocal identity drift checks
Lead double alignment
Harmony blend automation
Voice model withdrawal queue""",
    "mixing_mastering_and_spatial_audio": """Stereo PCM master packaging
PCM format and duration inspection
Stem sample alignment report
Integrated loudness measurement
True peak detection
Phase correlation meter
Mono compatibility check
Bus routing templates
Dynamics automation
Stereo width control
Vocal de-essing
Mix revision snapshots
Reference level matching
Atmos object placement
ADM BWF export
Binaural fold-down preview
Apple Digital Master review
Vinyl side sequencing
Dither and depth conversion
Master translation notes""",
    "film_tv_and_gaming_sync_scoring": """Sync placement clearance sheet
Cue duration from PCM frames
Music supervisor pitch board
Scene spotting notes
Synchronization fee proposals
Master use fee schedule
Cue sheet revision history
Game loop transitions
Interactive score layers
Adaptive intensity controls
Stem switching rules
Trailer edit markers
Dialogue ducking
Theme variation planner
Scene tempo mapping
Picture lock change detection
Game middleware export
Scoring stage booking
Cue delivery checklist
License renewal reminders""",
    "live_touring_dj_and_concert_production": """Show playback asset list
Playback duration report
Tour setlist planner
Venue input list
Stage plot designer
Monitor mix sheets
Click track routing
Show timecode mapping
DJ crate organization
Transition cue points
Crossfade planning
Stage lighting triggers
Concert visual cues
Playback redundancy checks
Tour rehearsal notes
Guest performer agreements
Setlist reporting
Tour settlement worksheet
Merchandise inventory counts
Show recording review""",
    "ddex_distribution_and_pro_publishing": """ISRC and ISWC metadata sheet
DDEX ERN 4.3 package review
Distributor credit export
PRO affiliation statement
Release metadata preflight
DSP recipient delivery
Distributor acknowledgement tracker
UPC and EAN reconciliation
Territorial deal schedule
Release date coordination
Pre-save campaign routing
Explicit content notices
DSP artist mapping
Localized title metadata
Catalog takedown requests
Revenue statement import
Unmatched usage queue
Publishing registration dispatch
Duplicate release detection
Catalog migration mapping""",
    "music_videos_and_visual_albums": """Video soundtrack source sheet
Music video credit roll
Visual album sequence planner
Performance storyboard
Lip sync review
Lyric video timing
Director treatment archive
Wardrobe continuity log
Footage clearance
Location release register
Choreography cue board
Shot to beat markers
Vertical teaser crops
Clean broadcast cut
Visual effects handoff
Subtitle language review
Visual album chaptering
Thumbnail shortlist
Video distribution metadata
Premiere review links""",
    "artist_branding_and_fan_monetization": """Artist credit card
Label revenue share preview
Artist biography versions
Electronic press kit
Fan club permissions
Merchandise mockups
Concert announcement calendar
Audience segmentation
Fan remix permissions
Membership tier editor
Brand partnership review
Campaign conversion reports
Ticket attribution
Email opt-in audit
Social content approvals
Presale dashboard
Merchandise royalty reports
Fan feedback summaries
Release anniversary reminders
Artist catalog portability""",
}

REPORTS = {
    1,
    2,
    3,
    4,
    5,
    6,
    21,
    22,
    23,
    43,
    61,
    62,
    101,
    121,
    141,
    143,
    144,
    145,
    161,
    162,
    181,
    182,
}
OUTPUTS = {
    **{i: "JSON" for i in REPORTS},
    41: "WAV_MULTI_TRACK_STEMS",
    42: "PCM_REPORT",
    81: "WAV_STEREO_MASTER",
    82: "PCM_REPORT",
    83: "PCM_REPORT",
    **{i: "PCM_REPORT" for i in (84, 85, 86, 87)},
    102: "PCM_REPORT",
    122: "PCM_REPORT",
    142: "DDEX_ERN_43_PACKAGE",
}


@dataclass(frozen=True)
class MusicCapability:
    capability_id: int
    division: str
    name: str
    output: str | None


def build_music_capability_catalog():
    result = {}
    for division, entries in GROUPS.items():
        names = entries.splitlines()
        if len(names) != 20:
            raise ValueError(division)
        for name in names:
            i = len(result) + 1
            result[i] = MusicCapability(i, division, name, OUTPUTS.get(i))
    if len(result) != 200 or len({c.name for c in result.values()}) != 200:
        raise ValueError("invalid music registry")
    return result
