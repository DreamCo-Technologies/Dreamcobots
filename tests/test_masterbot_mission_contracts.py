import unittest
from tools.validate_masterbot_mission_contracts import PRIORITY, validate

class MasterbotMissionContractTests(unittest.TestCase):
    def setUp(self):
        names = [f"MasterBot{i}" for i in range(1, 66)]
        names[14] = "CommandCore"
        names[40] = "DreamCodeLab"
        names[3] = "DreamAIInfra"
        names[44] = "DreamAgents"
        names[6] = "DreamData"
        names[45] = "DreamResearch"
        names[46] = "DreamBenchmark"
        names[47] = "DreamKnowledge"
        names[8] = "DreamAutomation"
        names[55] = "DreamSecurity"
        names[49] = "DreamIntegration"
        names[48] = "DreamEvolution"
        names[0] = "DreamFinance"
        names[56] = "DreamProduct"
        names[57] = "DreamOperations"
        # Use the actual priority identities exactly once in the synthetic registry.
        for i, name in enumerate(PRIORITY):
            if name in names and names.index(name) != i:
                names[names.index(name)] = f"UnusedMasterBot{names.index(name)+1}"
            names[i] = name
        self.registry={"divisions":[{"id":i+1,"name":n} for i,n in enumerate(names)]}
        self.rows=[]
        for i,n in enumerate(names):
            rank = PRIORITY.index(n)+1 if n in PRIORITY else None
            self.rows.append({"masterbot_id":i+1,"masterbot_name":n,"slug":f"masterbot-{i+1}",
                "role_type":"shared_platform","mission":"A sufficiently detailed mission for this MasterBot division.",
                "serves":["users"],"outcome":"A measurable outcome for users and operators.",
                "authority_boundary":"Consequential actions require explicit authorization and human review.",
                "focus_areas":["one","two","three"],"priority":rank,
                "routing":{"primary_masterbot_id":i+1,"domain_ownership":"identity_only_until_crosswalk_owner_approval"},
                "package":{"status":"SPEC_ONLY"}})
        self.doc={"schema":"dreamco.masterbot_65_mission_contracts.v1","canonical_count":65,"priority_sequence":PRIORITY,"divisions":self.rows}
        self.schema={"$id":"https://dreamco-technologies.github.io/Dreamcobots/schemas/masterbot-65-mission-contracts.schema.json",
            "required":["schema","canonical_count","divisions"],"properties":{"schema":{"const":"dreamco.masterbot_65_mission_contracts.v1"}},
            "$defs":{"division":{"required":["masterbot_id","masterbot_name","mission"]}}}
    def test_valid_contract_set(self):
        self.assertEqual(validate(self.doc,self.registry,self.schema),[])
    def test_duplicate_slug_rejected(self):
        self.rows[1]["slug"]=self.rows[0]["slug"]
        self.assertTrue(any("slugs must be unique" in e for e in validate(self.doc,self.registry,self.schema)))
    def test_unapproved_ownership_stays_blocked(self):
        self.rows[0]["routing"]["domain_ownership"]="approved"
        self.assertTrue(any("ownership must remain blocked" in e for e in validate(self.doc,self.registry,self.schema)))
    def test_registry_identity_mismatch_rejected(self):
        self.rows[0]["masterbot_name"]="Wrong"
        self.assertTrue(any("canonical registry" in e for e in validate(self.doc,self.registry,self.schema)))
    def test_missing_required_schema_field_rejected(self):
        del self.rows[0]["mission"]
        self.assertTrue(any("schema field mission is required" in e for e in validate(self.doc,self.registry,self.schema)))

if __name__ == "__main__": unittest.main()
